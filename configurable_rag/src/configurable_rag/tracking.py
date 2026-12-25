"""Required PostgreSQL record of every request: audit trail, chat history, tokens, latency and feedback.

A request row is written before work starts and completed when it ends, so a crash still leaves a trace and
nothing runs unrecorded while the database is down. Transactions are short; none is held during a model call.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator, Literal

import sqlalchemy as sa
from pydantic import Field
from sqlalchemy.dialects.postgresql import JSONB

from .adapters.common import connect_args, postgres_engine
from .config import Config, Strict, Tracking
from .errors import AccessDenied, Busy, ConfigurationError, IntegrationError

logger = logging.getLogger(__name__)

# Applied in order, once each, and never edited after release: change the tables by appending a version.
MIGRATIONS: list[tuple[str, ...]] = [
    (
        "CREATE TABLE {ns}_requests (id TEXT PRIMARY KEY, operation TEXT NOT NULL, "
        "scope_key TEXT NOT NULL, scope JSONB NOT NULL, session_key TEXT, session_id TEXT, "
        "status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL, finished_at TIMESTAMPTZ, "
        "latency_seconds DOUBLE PRECISION, question TEXT, resolved_question TEXT, answer TEXT, model TEXT, "
        "sources JSONB, detail JSONB, trace JSONB, model_calls INTEGER NOT NULL DEFAULT 0, "
        "prompt_tokens BIGINT NOT NULL DEFAULT 0, completion_tokens BIGINT NOT NULL DEFAULT 0, "
        "escalations INTEGER NOT NULL DEFAULT 0, retrieval_failures INTEGER NOT NULL DEFAULT 0, "
        "tool_calls INTEGER NOT NULL DEFAULT 0, tool_failures INTEGER NOT NULL DEFAULT 0, "
        "abstentions INTEGER NOT NULL DEFAULT 0, erased BOOLEAN NOT NULL DEFAULT FALSE)",
        "CREATE INDEX {ns}_requests_scope ON {ns}_requests (scope_key, created_at)",
        "CREATE INDEX {ns}_requests_session ON {ns}_requests (session_key, created_at)",
        "CREATE INDEX {ns}_requests_created ON {ns}_requests (created_at)",
        "CREATE TABLE {ns}_sessions (key TEXT PRIMARY KEY, state JSONB NOT NULL, "
        "expires_at TIMESTAMPTZ NOT NULL, lease TEXT, lease_until TIMESTAMPTZ NOT NULL)",
        "CREATE TABLE {ns}_feedback (id TEXT PRIMARY KEY, request_id TEXT NOT NULL UNIQUE "
        "REFERENCES {ns}_requests (id) ON DELETE CASCADE, scope_key TEXT NOT NULL, payload JSONB NOT NULL, "
        "approved BOOLEAN NOT NULL DEFAULT FALSE, updated_at TIMESTAMPTZ NOT NULL)",
        "CREATE TABLE {ns}_checkpoints (key TEXT PRIMARY KEY, state JSONB NOT NULL, "
        "updated_at TIMESTAMPTZ NOT NULL)",
    ),
    (
        "ALTER TABLE {ns}_requests ADD COLUMN attempts INTEGER NOT NULL DEFAULT 1",
        "ALTER TABLE {ns}_requests ADD COLUMN lease_until TIMESTAMPTZ",
        "ALTER TABLE {ns}_requests ADD COLUMN resume_until TIMESTAMPTZ",
        "CREATE INDEX {ns}_requests_resume ON {ns}_requests (resume_until) WHERE resume_until IS NOT NULL",
    ),
]
# LangGraph creates and upgrades these. Request ids keep the packages that share them apart.
WORKFLOW_TABLES = ("checkpoint_writes", "checkpoint_blobs", "checkpoints")

COUNTERS = (
    "model_calls",
    "prompt_tokens",
    "completion_tokens",
    "escalations",
    "retrieval_failures",
    "tool_calls",
    "tool_failures",
    "abstentions",
)
TEXT_FIELDS = ("question", "resolved_question", "answer", "detail")
# Trace values that cannot contain user text. Numbers and booleans are always kept.
SAFE_TRACE = (
    "event",
    "route",
    "alias",
    "actual_model",
    "operation",
    "error_type",
    "name",
    "status",
    "kind",
    "usage",
)
EMPTY_SESSION: dict[str, Any] = {"summary": "", "turns": []}
PURGE_SECONDS, PURGE_BATCH = 3600, 5000


class FeedbackInput(Strict):
    request_id: str = Field(min_length=1, max_length=100)
    rating: Literal["helpful", "unhelpful"]
    comment: str = Field(default="", max_length=4000)
    reference: str | None = Field(default=None, max_length=16000)
    expected_sources: list[str] = Field(default_factory=list, max_length=100)


def scope_key(scope: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(scope, sort_keys=True, default=str).encode()).hexdigest()


def storable(value: Any) -> Any:
    """PostgreSQL rejects NUL characters and lone surrogates, which PDFs and hostile input can contain."""
    if isinstance(value, str):
        return value.replace("\x00", "").encode("utf-8", "replace").decode("utf-8")
    if isinstance(value, dict):
        return {storable(str(key)): storable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [storable(item) for item in value]
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if value - value == 0 else None  # JSON has no NaN or infinity
    return storable(str(value))


def measure(trace: list[dict[str, Any]]) -> dict[str, int]:
    usages = [event.get("usage") or {} for event in trace if event.get("event") == "model_success"]

    def count(*names: str) -> int:
        return sum(event.get("event") in names for event in trace)

    return {
        "prompt_tokens": sum(usage.get("prompt_tokens") or 0 for usage in usages),
        "completion_tokens": sum(usage.get("completion_tokens") or 0 for usage in usages),
        "escalations": count("quality_escalation"),
        "retrieval_failures": count("retrieval_error")
        + sum(e.get("event") == "retrieval_complete" and e.get("hit_count") == 0 for e in trace),
        "tool_calls": count("tool_success", "tool_error"),
        "tool_failures": count("tool_error"),
    }


def create_tracking(config: Config) -> TrackingStore:
    cfg = config.tracking
    engine = postgres_engine(
        cfg.connection_env,
        cfg.timeout_seconds,
        "PostgreSQL is required for chat history, usage and the audit trail",
    )
    return TrackingStore(engine, cfg)


class TrackingStore:
    """Thread-safe; one instance can serve every worker in a process."""

    def __init__(self, engine: sa.Engine, config: Tracking) -> None:
        self.engine, self.config = engine, config
        self._lock, self._ready, self._purged = threading.Lock(), False, 0.0
        self._saver: Any = None
        self._pool: Any = None
        ns, metadata = config.namespace, sa.MetaData()
        as_json = sa.JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
        when = sa.DateTime(timezone=True)
        # Column types only: MIGRATIONS creates the tables.
        self.requests = sa.Table(
            f"{ns}_requests",
            metadata,
            sa.Column("id", sa.Text, primary_key=True),
            *(
                sa.Column(name, sa.Text)
                for name in ("operation", "scope_key", "session_key", "session_id", "status", "model")
            ),
            *(sa.Column(name, sa.Text) for name in ("question", "resolved_question", "answer")),
            *(sa.Column(name, as_json) for name in ("scope", "sources", "detail", "trace")),
            *(sa.Column(name, when) for name in ("created_at", "finished_at", "lease_until", "resume_until")),
            sa.Column("attempts", sa.Integer),
            *(sa.Column(name, sa.BigInteger) for name in COUNTERS),
            sa.Column("latency_seconds", sa.Double),
            sa.Column("erased", sa.Boolean),
        )
        self.sessions = sa.Table(
            f"{ns}_sessions",
            metadata,
            sa.Column("key", sa.Text, primary_key=True),
            sa.Column("state", as_json),
            sa.Column("expires_at", when),
            sa.Column("lease", sa.Text),
            sa.Column("lease_until", when),
        )
        self.feedback_table = sa.Table(
            f"{ns}_feedback",
            metadata,
            sa.Column("id", sa.Text, primary_key=True),
            sa.Column("request_id", sa.Text),
            sa.Column("scope_key", sa.Text),
            sa.Column("payload", as_json),
            sa.Column("approved", sa.Boolean),
            sa.Column("updated_at", when),
        )
        self.checkpoints = sa.Table(
            f"{ns}_checkpoints",
            metadata,
            sa.Column("key", sa.Text, primary_key=True),
            sa.Column("state", as_json),
            sa.Column("updated_at", when),
        )

    # Connection and tables

    @property
    def _postgres(self) -> bool:
        return self.engine.dialect.name == "postgresql"

    @contextmanager
    def _begin(self) -> Iterator[sa.Connection]:
        self.prepare()
        with self._transaction() as con:
            yield con

    @contextmanager
    def _transaction(self) -> Iterator[sa.Connection]:
        try:
            with self.engine.begin() as con:
                yield con
        except sa.exc.SQLAlchemyError as exc:
            # The driver message can contain addresses and values, so only the type is reported.
            name = type(exc).__name__
            logger.warning("storage_failed", extra={"operation": "tracking", "error_type": name})
            raise IntegrationError(
                f"Tracking database is unavailable or rejected the request ({name})"
            ) from exc

    def _advisory(self, con: sa.Connection, name: str) -> bool:
        """Take a lock that other servers see and PostgreSQL drops when the transaction ends."""
        if not self._postgres:
            return True
        key = int.from_bytes(hashlib.sha256(name.encode()).digest()[:8], "big", signed=True)
        return bool(con.execute(sa.select(sa.func.pg_try_advisory_xact_lock(key))).scalar())

    def prepare(self) -> None:
        """Create or upgrade the tables. Several servers can start at the same time."""
        if self._ready:
            return
        with self._lock:
            deadline = time.monotonic() + self.config.timeout_seconds
            while not self._ready:
                with self._transaction() as con:
                    self._ready = self._upgrade(con)
                if not self._ready:
                    if time.monotonic() > deadline:
                        raise IntegrationError("Another server is still upgrading the tracking tables; retry")
                    time.sleep(0.1)

    def _upgrade(self, con: sa.Connection) -> bool:
        ns = self.config.namespace
        table = f"{ns}_schema_version"

        def current() -> int:
            if not sa.inspect(con).has_table(table):
                return 0
            return con.execute(sa.text(f"SELECT max(version) FROM {table}")).scalar() or 0

        version = current()
        if version < len(MIGRATIONS):
            if not self._advisory(con, table):
                return False
            version = current()  # another server may have finished between the check and the lock
            if version == 0:
                con.execute(
                    sa.text(
                        f"CREATE TABLE IF NOT EXISTS {table} (version INTEGER PRIMARY KEY, applied_at TEXT)"
                    )
                )
            for number, statements in enumerate(MIGRATIONS[version:], version + 1):
                for statement in statements:
                    con.execute(sa.text(statement.format(ns=ns)))
                con.execute(
                    sa.text(f"INSERT INTO {table} VALUES (:number, :at)"),
                    {"number": number, "at": datetime.now(timezone.utc).isoformat()},
                )
        elif version > len(MIGRATIONS):
            raise ConfigurationError(
                "Tracking tables belong to a newer package version; upgrade this package"
            )
        return True

    def _now(self, con: sa.Connection) -> datetime:
        # Servers can disagree about the time; leases and retention use the database clock.
        if self._postgres:
            return con.execute(sa.select(sa.func.clock_timestamp())).scalar_one()
        return datetime.fromtimestamp(time.time(), timezone.utc)

    def _purge(self) -> None:
        if self._purged and time.monotonic() - self._purged < PURGE_SECONDS:
            return
        self._purged = time.monotonic()
        try:
            while True:
                with self._begin() as con:
                    now, r = self._now(con), self.requests
                    con.execute(
                        self.sessions.delete().where(
                            self.sessions.c.expires_at <= now, self.sessions.c.lease_until <= now
                        )
                    )
                    old = con.scalars(
                        sa.select(r.c.id)
                        .where(r.c.created_at < now - timedelta(days=self.config.retention_days))
                        .limit(PURGE_BATCH)
                    ).all()
                    ended = con.scalars(
                        sa.select(r.c.id)
                        .where(
                            r.c.resume_until <= now,
                            sa.or_(r.c.lease_until.is_(None), r.c.lease_until <= now),
                        )
                        .limit(PURGE_BATCH)
                    ).all()
                    self._forget_steps(con, [*old, *ended])
                    if old:
                        f = self.feedback_table
                        con.execute(f.delete().where(f.c.request_id.in_(old)))
                        con.execute(r.delete().where(r.c.id.in_(old)))
                if max(len(old), len(ended)) < PURGE_BATCH:
                    return
        except IntegrationError:
            logger.warning("tracking_purge_failed")  # retried in an hour; it must not block requests

    # Saved steps of unfinished requests

    @property
    def resumable(self) -> bool:
        return self.config.store_text and self.config.resume_hours > 0

    def saver(self) -> Any:
        """LangGraph's own PostgreSQL store, or None when nothing may be kept."""
        if not self.resumable:
            return None
        self.prepare()
        with self._lock:
            if self._saver is None:
                self._saver = self._postgres_saver() if self._postgres else self._memory_saver()
            return self._saver

    @staticmethod
    def _memory_saver() -> Any:
        from langgraph.checkpoint.memory import InMemorySaver

        return InMemorySaver()

    def _postgres_saver(self) -> Any:
        import psycopg
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        seconds = self.config.timeout_seconds
        # LangGraph needs its own connections: it uses psycopg directly and commits every statement.
        pool = ConnectionPool(
            self.engine.url.set(drivername="postgresql").render_as_string(hide_password=False),
            min_size=0,
            max_size=5,
            timeout=seconds,
            check=ConnectionPool.check_connection,
            open=True,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "row_factory": dict_row,
                **connect_args(self.engine.url, seconds),
            },
        )
        lock = "SELECT {}(hashtextextended('rag_workflow_tables', 0)) AS done"
        deadline = time.monotonic() + seconds
        try:
            with pool.connection() as con:
                while not con.execute(lock.format("pg_try_advisory_lock")).fetchone()["done"]:
                    if time.monotonic() > deadline:
                        raise IntegrationError("Another server is still creating the workflow tables; retry")
                    time.sleep(0.1)
                try:
                    PostgresSaver(con).setup()
                finally:
                    con.execute(lock.format("pg_advisory_unlock"))
        except BaseException as exc:
            pool.close()
            if isinstance(exc, psycopg.Error):
                name = type(exc).__name__
                raise IntegrationError(f"Workflow tables could not be created ({name})") from exc
            raise
        self._pool = pool
        return PostgresSaver(pool)

    def _forget_steps(self, con: sa.Connection, ids: list[str]) -> None:
        """Delete the saved steps in the same transaction as the change that made them useless."""
        if not ids:
            return
        if self._postgres:
            # Without the saver, the tables may not exist: nothing was ever saved here.
            if con.execute(sa.text("SELECT to_regclass('checkpoint_writes')")).scalar() is not None:
                for table in WORKFLOW_TABLES:
                    con.execute(sa.text(f"DELETE FROM {table} WHERE thread_id = ANY(:ids)"), {"ids": ids})
        elif self._saver is not None:
            for identity in ids:
                self._saver.delete_thread(identity)
        r = self.requests
        con.execute(r.update().where(r.c.id.in_(ids)).values(resume_until=None))

    def reopen(self, request_id: str, scope: dict[str, Any], seconds: float) -> dict[str, Any]:
        """Claim a stopped request for another attempt. Only one server can win."""
        r = self.requests
        mine = (r.c.id == request_id, r.c.scope_key == scope_key(scope), r.c.operation == "ask")
        with self._begin() as con:
            now = self._now(con)
            row = con.execute(sa.select(r).where(*mine).with_for_update()).mappings().first()
            if row is None:
                raise AccessDenied("Unknown request in this scope")
            busy = r.c.lease_until > now
            if con.execute(sa.select(r.c.id).where(*mine, busy)).first():
                raise Busy("The request is still running")
            changed = con.execute(
                r.update()
                .where(*mine, r.c.resume_until > now)
                .values(
                    status="started",
                    attempts=r.c.attempts + 1,
                    lease_until=now + timedelta(seconds=seconds),
                )
            ).rowcount
            if not changed:
                raise ConfigurationError(
                    "The request cannot be resumed: it finished, its chat was deleted, or it is too old"
                )
        return {**row, "attempts": row["attempts"] + 1}

    # Audit trail

    def start(
        self,
        request_id: str,
        operation: str,
        scope: dict[str, Any],
        *,
        question: str | None = None,
        session_id: str | None = None,
        session_key: str | None = None,
        lease_seconds: float | None = None,
    ) -> None:
        """lease_seconds marks a request whose steps are saved, and how long this attempt can take."""
        self._purge()
        with self._begin() as con:
            now = self._now(con)
            if con.execute(sa.select(self.requests.c.id).where(self.requests.c.id == request_id)).first():
                raise ConfigurationError("request_id was already used; resume that request or use a new id")
            keep = lease_seconds is not None and self.resumable
            con.execute(
                self.requests.insert().values(
                    id=request_id,
                    operation=operation,
                    scope_key=scope_key(scope),
                    scope=storable(scope),
                    session_id=session_id,
                    session_key=session_key,
                    status="started",
                    created_at=now,
                    attempts=1,
                    lease_until=now + timedelta(seconds=lease_seconds) if keep else None,
                    resume_until=now + timedelta(hours=self.config.resume_hours) if keep else None,
                    question=storable(question) if self.config.store_text else None,
                    erased=False,
                    **dict.fromkeys(COUNTERS, 0),
                )
            )

    def finish(
        self,
        request_id: str,
        trace: list[dict[str, Any]],
        values: dict[str, Any],
        *,
        attempt: int = 1,
        resumable: bool = False,
    ) -> None:
        """Complete the row. The saved steps go too, unless another attempt can use them."""
        values = {key: storable(value) for key, value in values.items()}
        if not self.config.store_text:
            values = {key: value for key, value in values.items() if key not in TEXT_FIELDS}
            trace = [
                {k: v for k, v in event.items() if k in SAFE_TRACE or isinstance(v, (bool, int, float))}
                for event in trace
            ]
        r, measured = self.requests, measure(trace)
        with self._begin() as con:
            row = con.execute(
                sa.select(r.c.erased, r.c.attempts, r.c.resume_until)
                .where(r.c.id == request_id)
                .with_for_update()
            ).first()
            if row is None or row.attempts != attempt:
                logger.warning("late_attempt_ignored")  # a newer attempt owns the row
                return
            if row.erased:  # the chat was deleted between the answer and this write
                values.update(dict.fromkeys(TEXT_FIELDS))
                trace = []
            if row.resume_until is not None and not resumable:
                self._forget_steps(con, [request_id])
            con.execute(
                r.update()
                .where(r.c.id == request_id)
                .values(
                    finished_at=self._now(con),
                    lease_until=None,
                    trace=storable(trace),
                    **measured,
                    **values,
                )
            )

    def audit(
        self,
        scope: dict[str, Any] | None,
        *,
        request_id: str | None = None,
        session_key: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Newest first. scope=None reads every scope, for trusted operators only."""
        r = self.requests
        query = sa.select(r).order_by(r.c.created_at.desc(), r.c.id).limit(limit)
        if scope is not None:
            query = query.where(r.c.scope_key == scope_key(scope))
        if request_id is not None:
            query = query.where(r.c.id == request_id)
        if session_key is not None:
            query = query.where(r.c.session_key == session_key)
        with self._begin() as con:
            rows = con.execute(query).mappings().all()
        hidden = ("scope_key", "session_key", "lease_until")
        return [
            {
                key: value.isoformat() if isinstance(value, datetime) else value
                for key, value in row.items()
                if key not in hidden
            }
            for row in rows
        ]

    def history(self, session_key: str, limit: int) -> list[dict[str, Any]]:
        """The latest turns of one chat, oldest first."""
        fields = ("id", "created_at", "status", "question", "answer")
        rows = self.audit(None, session_key=session_key, limit=limit)
        return [{key: row[key] for key in fields} for row in reversed(rows)]

    def metrics(self, scope: dict[str, Any]) -> dict[str, Any]:
        r = self.requests
        mine = (r.c.scope_key == scope_key(scope), r.c.operation == "ask")
        with self._begin() as con:
            statuses = dict(
                con.execute(sa.select(r.c.status, sa.func.count()).where(*mine).group_by(r.c.status)).all()
            )
            totals = con.execute(
                sa.select(
                    sa.func.count(r.c.latency_seconds).label("timed"),
                    sa.func.avg(r.c.latency_seconds).label("mean"),
                    *(sa.func.coalesce(sa.func.sum(r.c[name]), 0).label(name) for name in COUNTERS),
                ).where(*mine)
            ).one()
            slowest = con.execute(
                sa.select(r.c.latency_seconds)
                .where(*mine, r.c.latency_seconds.is_not(None))
                .order_by(r.c.latency_seconds)
                .offset(max(0, (95 * totals.timed + 99) // 100 - 1))
                .limit(1)
            ).scalar()
        return {
            "requests": sum(statuses.values()),
            "statuses": statuses,
            "mean_latency_seconds": float(totals.mean or 0),
            "p95_latency_seconds": slowest or 0,
            **{name: int(getattr(totals, name)) for name in COUNTERS},
            "usage_note": "Token counts include only provider-reported usage; missing usage is not estimated.",
        }

    # Chat memory: one request at a time per session, across every server

    def acquire(self, key: str, seconds: float) -> tuple[str, dict[str, Any]]:
        from sqlalchemy.dialects import postgresql, sqlite

        token, s = uuid.uuid4().hex, self.sessions
        dialect = postgresql if self._postgres else sqlite
        with self._begin() as con:
            now = self._now(con)
            until = now + timedelta(seconds=seconds)
            statement = dialect.insert(s).values(
                key=key, state=EMPTY_SESSION, expires_at=until, lease=token, lease_until=until
            )
            row = con.execute(
                statement.on_conflict_do_update(
                    index_elements=[s.c.key],
                    set_={
                        "state": sa.case((s.c.expires_at > now, s.c.state), else_=statement.excluded.state),
                        "expires_at": sa.case(
                            (s.c.expires_at > now, s.c.expires_at), else_=statement.excluded.expires_at
                        ),
                        "lease": token,
                        "lease_until": until,
                    },
                    where=s.c.lease_until <= now,
                ).returning(s.c.state)
            ).first()
        if row is None:
            raise Busy("Session is processing another request")
        return token, row.state

    def commit(self, key: str, token: str, state: dict[str, Any], ttl: int) -> None:
        s = self.sessions
        with self._begin() as con:
            now = self._now(con)
            changed = con.execute(
                s.update()
                .where(s.c.key == key, s.c.lease == token, s.c.lease_until > now)
                .values(
                    state=storable(state),
                    expires_at=now + timedelta(seconds=ttl),
                    lease=None,
                    lease_until=now,
                )
            ).rowcount
        if changed != 1:
            raise Busy("Session lease expired; retry the turn")

    def release(self, key: str, token: str) -> None:
        s = self.sessions
        with self._begin() as con:
            con.execute(
                s.update()
                .where(s.c.key == key, s.c.lease == token)
                .values(lease=None, lease_until=self._now(con))
            )

    def delete_session(self, key: str) -> None:
        """Forget a chat: its memory, text and feedback. Audit rows stay, without their text."""
        s, r, f = self.sessions, self.requests, self.feedback_table
        with self._begin() as con:
            con.execute(s.delete().where(s.c.key == key, s.c.lease_until <= self._now(con)))
            if con.execute(sa.select(s.c.key).where(s.c.key == key)).first():
                raise Busy("Session is processing another request")
            chat = sa.select(r.c.id).where(r.c.session_key == key)
            self._forget_steps(con, list(con.scalars(chat.where(r.c.resume_until.is_not(None)))))
            con.execute(f.delete().where(f.c.request_id.in_(chat)))
            con.execute(
                r.update()
                .where(r.c.session_key == key)
                .values(trace=None, erased=True, **dict.fromkeys(TEXT_FIELDS))
            )

    # Reviewed feedback

    def feedback(self, data: FeedbackInput, scope: dict[str, Any]) -> str:
        r, f, key = self.requests, self.feedback_table, scope_key(scope)
        payload = storable(data.model_dump())
        with self._begin() as con:
            now = self._now(con)
            # The row lock makes two submissions for one request take turns.
            known = con.execute(
                sa.select(r.c.id)
                .where(
                    r.c.id == data.request_id,
                    r.c.scope_key == key,
                    r.c.operation == "ask",
                    r.c.created_at >= now - timedelta(days=self.config.retention_days),
                )
                .with_for_update()
            ).first()
            if not known:
                raise AccessDenied("Unknown or expired request in this scope")
            identity = con.execute(
                f.update()
                .where(f.c.request_id == data.request_id)
                .values(payload=payload, approved=False, updated_at=now)  # an edit needs a new review
                .returning(f.c.id)
            ).scalar()
            if identity is None:
                identity = uuid.uuid4().hex
                con.execute(
                    f.insert().values(
                        id=identity,
                        request_id=data.request_id,
                        scope_key=key,
                        payload=payload,
                        approved=False,
                        updated_at=now,
                    )
                )
        return identity

    def approve(self, identity: str, scope: dict[str, Any]) -> None:
        f = self.feedback_table
        mine = (f.c.id == identity, f.c.scope_key == scope_key(scope))
        with self._begin() as con:
            row = con.execute(sa.select(f.c.payload).where(*mine).with_for_update()).first()
            if not row:
                raise AccessDenied("Unknown feedback in this scope")
            if not row.payload["reference"] or not row.payload["expected_sources"]:
                raise ConfigurationError("Reviewed evaluation feedback needs reference and expected_sources")
            con.execute(f.update().where(*mine).values(approved=True))

    def export(self, scope: dict[str, Any]) -> list[dict[str, Any]]:
        r, f = self.requests, self.feedback_table
        with self._begin() as con:
            rows = con.execute(
                sa.select(
                    sa.func.coalesce(r.c.resolved_question, r.c.question).label("question"), f.c.payload
                )
                .join(r, r.c.id == f.c.request_id)
                .where(f.c.scope_key == scope_key(scope), f.c.approved)
                .order_by(r.c.created_at)
            ).all()
        return [
            {
                "question": row.question,
                "reference": row.payload["reference"],
                "expected_sources": row.payload["expected_sources"],
            }
            for row in rows
            if row.question
        ]

    # Database import checkpoints

    @contextmanager
    def exclusive(self, name: str) -> Iterator[None]:
        """Let only one server run a job. A lost connection frees it."""
        self.prepare()
        with self._transaction() as con:
            if not self._advisory(con, name):
                raise Busy("This job is already running")
            yield

    def checkpoint(self, key: str) -> dict[str, Any] | None:
        with self._begin() as con:
            return con.execute(
                sa.select(self.checkpoints.c.state).where(self.checkpoints.c.key == key)
            ).scalar()

    def save_checkpoint(self, key: str, state: dict[str, Any]) -> None:
        c = self.checkpoints
        with self._begin() as con:
            values = {"state": state, "updated_at": self._now(con)}
            if not con.execute(c.update().where(c.c.key == key).values(**values)).rowcount:
                con.execute(c.insert().values(key=key, **values))

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = self._saver = None
        self.engine.dispose()
