"""Short SQLite transactions for sessions, metrics and reviewed feedback. No model calls under DB locks."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Literal

from pydantic import Field

from .config import Strict
from .errors import AccessDenied, Busy, ConfigurationError, IntegrationError


class FeedbackInput(Strict):
    request_id: str = Field(min_length=1, max_length=100)
    rating: Literal["helpful", "unhelpful"]
    comment: str = Field(default="", max_length=4000)
    reference: str | None = Field(default=None, max_length=16000)
    expected_sources: list[str] = Field(default_factory=list, max_length=100)


def scope_key(scope: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(scope, sort_keys=True, default=str).encode()).hexdigest()


class StateStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.executescript(
                "CREATE TABLE IF NOT EXISTS sessions (key TEXT PRIMARY KEY, payload TEXT NOT NULL, "
                "expires REAL NOT NULL, lease TEXT, lease_until REAL NOT NULL DEFAULT 0);"
                "CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, scope TEXT NOT NULL, "
                "created REAL NOT NULL, payload TEXT NOT NULL);"
                "CREATE INDEX IF NOT EXISTS request_scope ON requests(scope,created);"
                "CREATE TABLE IF NOT EXISTS feedback (id TEXT PRIMARY KEY, request_id TEXT NOT NULL, "
                "scope TEXT NOT NULL, payload TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0, "
                "UNIQUE(request_id,scope));"
            )

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        try:
            con = sqlite3.connect(self.path, timeout=5)
        except sqlite3.Error as exc:
            raise IntegrationError("State storage connection failed") from exc
        try:
            with con:
                yield con
        except sqlite3.Error as exc:
            raise IntegrationError("State storage operation failed") from exc
        finally:
            con.close()

    def acquire(self, key: str, seconds: float) -> tuple[str, dict[str, Any]]:
        now, token = time.time(), uuid.uuid4().hex
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM sessions WHERE expires <= ? AND lease_until <= ?", (now, now))
            row = con.execute(
                "SELECT payload,expires,lease_until FROM sessions WHERE key=?", (key,)
            ).fetchone()
            if row and row[2] > now:
                raise Busy("Session is processing another request")
            state = json.loads(row[0]) if row and row[1] > now else {"summary": "", "turns": []}
            con.execute(
                "INSERT OR REPLACE INTO sessions VALUES (?,?,?,?,?)",
                (
                    key,
                    json.dumps(state),
                    row[1] if row else now + seconds,
                    token,
                    now + seconds,
                ),
            )
        return token, state

    def commit(self, key: str, token: str, state: dict[str, Any], ttl: int) -> None:
        now = time.time()
        with self.connect() as con:
            changed = con.execute(
                "UPDATE sessions SET payload=?,expires=?,lease=NULL,lease_until=0 "
                "WHERE key=? AND lease=? AND lease_until>?",
                (json.dumps(state), now + ttl, key, token, now),
            ).rowcount
            if changed != 1:
                raise Busy("Session lease expired; retry the turn")

    def release(self, key: str, token: str) -> None:
        with self.connect() as con:
            con.execute("UPDATE sessions SET lease=NULL,lease_until=0 WHERE key=? AND lease=?", (key, token))

    def delete_session(self, key: str) -> None:
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute("SELECT lease_until FROM sessions WHERE key=?", (key,)).fetchone()
            if row and row[0] > time.time():
                raise Busy("Session is processing another request")
            con.execute("DELETE FROM sessions WHERE key=?", (key,))

    def record(self, request_id: str, scope: dict[str, Any], payload: dict[str, Any], retention: int) -> None:
        with self.connect() as con:
            con.execute("DELETE FROM requests WHERE created < ?", (time.time() - retention * 86400,))
            con.execute("DELETE FROM feedback WHERE request_id NOT IN (SELECT id FROM requests)")
            con.execute(
                "INSERT INTO requests VALUES (?,?,?,?)",
                (request_id, scope_key(scope), time.time(), json.dumps(payload)),
            )

    def metrics(self, scope: dict[str, Any], retention: int) -> dict[str, Any]:
        with self.connect() as con:
            values = [
                json.loads(row[0])
                for row in con.execute(
                    "SELECT payload FROM requests WHERE scope=? AND created>=?",
                    (scope_key(scope), time.time() - retention * 86400),
                )
            ]
        statuses: dict[str, int] = {}
        for value in values:
            statuses[value["status"]] = statuses.get(value["status"], 0) + 1
        count = len(values)
        latency = sorted(v["latency_seconds"] for v in values)
        return {
            "requests": count,
            "statuses": statuses,
            "mean_latency_seconds": sum(latency) / count if count else 0,
            "p95_latency_seconds": latency[max(0, (95 * count + 99) // 100 - 1)] if count else 0,
            **{
                key: sum(v.get(key, 0) for v in values)
                for key in (
                    "model_calls",
                    "prompt_tokens",
                    "completion_tokens",
                    "escalations",
                    "retrieval_failures",
                    "tool_calls",
                    "tool_failures",
                    "abstentions",
                )
            },
            "usage_note": "Token counts include only provider-reported usage; missing usage is not estimated.",
        }

    def feedback(self, data: FeedbackInput, scope: dict[str, Any], retention: int) -> str:
        identity = uuid.uuid4().hex
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT 1 FROM requests WHERE id=? AND scope=? AND created>=?",
                (data.request_id, scope_key(scope), time.time() - retention * 86400),
            ).fetchone()
            if not row:
                raise AccessDenied("Unknown or expired request in this scope")
            # Editing feedback revokes prior review approval.
            con.execute(
                "INSERT INTO feedback VALUES (?,?,?,?,0) ON CONFLICT(request_id,scope) DO UPDATE "
                "SET payload=excluded.payload,approved=0",
                (identity, data.request_id, scope_key(scope), data.model_dump_json()),
            )
            identity = con.execute(
                "SELECT id FROM feedback WHERE request_id=? AND scope=?", (data.request_id, scope_key(scope))
            ).fetchone()[0]
        return identity

    def approve(self, identity: str, scope: dict[str, Any]) -> None:
        with self.connect() as con:
            row = con.execute(
                "SELECT payload FROM feedback WHERE id=? AND scope=?", (identity, scope_key(scope))
            ).fetchone()
            if not row:
                raise AccessDenied("Unknown feedback in this scope")
            data = FeedbackInput.model_validate_json(row[0])
            if not data.reference or not data.expected_sources:
                raise ConfigurationError("Reviewed evaluation feedback needs reference and expected_sources")
            con.execute("UPDATE feedback SET approved=1 WHERE id=?", (identity,))

    def export(self, scope: dict[str, Any], retention: int) -> list[dict[str, Any]]:
        with self.connect() as con:
            rows = con.execute(
                "SELECT r.payload,f.payload FROM feedback f JOIN requests r ON r.id=f.request_id "
                "WHERE f.scope=? AND f.approved=1 AND r.created>=?",
                (scope_key(scope), time.time() - retention * 86400),
            ).fetchall()
        return [
            {
                "question": json.loads(request)["question"],
                "reference": json.loads(feedback)["reference"],
                "expected_sources": json.loads(feedback)["expected_sources"],
            }
            for request, feedback in rows
        ]
