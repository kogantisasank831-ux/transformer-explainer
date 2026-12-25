from __future__ import annotations

from typing import Any

from ..config import Config
from ..errors import ConfigurationError
from ..filters import sql_field, sql_filter
from ..types import Chunk, Hit
from .common import from_payload, optional, payload, postgres_engine, rrf

EXACT_ROWS = 10_000


class PostgresStore:
    def __init__(self, config: Config, name: str) -> None:
        sa = optional("sqlalchemy", "postgres")
        from sqlalchemy.dialects.postgresql import JSONB

        self.config, self.name, self.sa = config, name, sa
        self.engine = postgres_engine(
            config.storage.connection_env, config.storage.timeout_seconds, "pgvector needs PostgreSQL"
        )
        metadata = sa.MetaData()
        columns = [
            sa.Column("id", sa.String, primary_key=True),
            sa.Column("document_id", sa.String, index=True),
            sa.Column("text", sa.Text),
            sa.Column("metadata", JSONB),
            sa.Column("payload", JSONB),
        ]
        if config.embeddings.enabled:
            pg = optional("pgvector.sqlalchemy", "postgres")
            columns.append(sa.Column("vector", pg.Vector(config.embeddings.dimensions)))
        self.table = sa.Table(name, metadata, *columns)
        self.metadata = metadata
        self._iterative: bool | None = None

    @property
    def _distance_column(self) -> Any:
        """HNSW indexes hold up to 2,000 dimensions, or 4,000 at half precision."""
        from pgvector.sqlalchemy import HALFVEC

        dimensions = self.config.embeddings.dimensions
        column = self.table.c.vector
        return column if dimensions <= 2000 else self.sa.cast(column, HALFVEC(dimensions))

    @property
    def _indexed(self) -> bool:
        cfg = self.config
        return (
            cfg.embeddings.enabled
            and cfg.storage.vector_index == "hnsw"
            and cfg.embeddings.dimensions <= 4000
        )

    def initialize(self) -> None:
        # DBA must install CREATE EXTENSION vector separately; no privilege escalation here.
        sa, t = self.sa, self.table
        self.metadata.create_all(self.engine)
        with self.engine.begin() as con:
            # Building an index on an existing large collection can outlast the query limit.
            con.execute(sa.text("SET LOCAL statement_timeout = 0"))
            con.execute(
                self.sa.text(
                    f"CREATE INDEX IF NOT EXISTS {self.name}_fts "
                    f"ON {self.name} USING gin(to_tsvector('simple', text))"
                )
            )
            # Lets PostgreSQL go straight to one tenant's rows instead of reading everyone's.
            for number, field in enumerate(self.config.metadata.scope_fields):
                index = sa.Index(
                    f"{self.name}_scope{number}", sql_field(field, t.c.metadata, self.config.metadata)
                )
                con.execute(sa.schema.CreateIndex(index, if_not_exists=True))
            for number, (field, rule) in enumerate(sorted(self.config.metadata.fields.items())):
                if rule.type == "list":  # the same expression as in sql_filter
                    index = sa.Index(f"{self.name}_list{number}", t.c.metadata[field], postgresql_using="gin")
                    con.execute(sa.schema.CreateIndex(index, if_not_exists=True))
            if self._indexed:
                half = self.config.embeddings.dimensions > 2000
                column = f"(vector::halfvec({self.config.embeddings.dimensions}))" if half else "vector"
                con.execute(
                    sa.text(
                        f"CREATE INDEX IF NOT EXISTS {self.name}_hnsw ON {self.name} USING hnsw "
                        f"({column} {'halfvec' if half else 'vector'}_cosine_ops)".replace("::", "\\:\\:")
                    )
                )

    def ping(self) -> None:
        with self.engine.connect() as con:
            if self.config.embeddings.enabled and not con.scalar(
                self.sa.text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ):
                raise ConfigurationError(
                    "Search by meaning needs pgvector. As a database administrator run: CREATE EXTENSION vector"
                )

    def replace(self, document_id: str, chunks: list[Chunk], scope: Any) -> None:
        from sqlalchemy.dialects.postgresql import insert

        policy = sql_filter(scope, self.table.c.metadata, self.config.metadata)
        with self.engine.begin() as con:
            con.execute(self.table.delete().where(self.table.c.document_id == document_id, policy))
            if chunks:
                values = [
                    {
                        "id": c.id,
                        "document_id": c.document_id,
                        "text": c.text,
                        "metadata": c.metadata,
                        "payload": payload(c),
                        **({"vector": list(c.vector)} if c.vector else {}),
                    }
                    for c in chunks
                ]
                con.execute(insert(self.table), values)

    def delete(self, document_id: str, scope: Any) -> None:
        self.replace(document_id, [], scope)

    def search(self, query: str, vector: list[float], filters: Any, strategy: str, limit: int) -> list[Hit]:
        from sqlalchemy.dialects import postgresql

        sa, t = self.sa, self.table
        policy = sql_filter(filters, t.c.metadata, self.config.metadata)
        lists: list[list[Hit]] = []
        with self.engine.connect() as con:
            if strategy in ("keyword", "hybrid"):
                document = sa.func.to_tsvector(sa.literal_column("'simple'"), t.c.text)
                # plainto_tsquery ANDs every word, so a question only matched chunks repeating all of it.
                # Match any word; ts_rank then favours chunks containing more of the distinct words.
                every_word = sa.func.plainto_tsquery(sa.literal_column("'simple'"), query)
                tsquery = sa.cast(
                    sa.func.replace(sa.cast(every_word, sa.Text), " & ", " | "), postgresql.TSQUERY
                )
                score = sa.func.ts_rank(document, tsquery, 1).label("score")
                stmt = (
                    sa.select(t.c.payload, score)
                    .where(policy, document.op("@@")(tsquery))
                    .order_by(score.desc(), t.c.id)
                    .limit(limit)
                )
                lists.append(
                    [
                        Hit(from_payload(row.payload), float(row.score), "postgres_fts")
                        for row in con.execute(stmt)
                    ]
                )
            if strategy in ("vector", "hybrid"):
                lists.append(self._nearest(con, vector, policy, limit))
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

    def _nearest(self, con: Any, vector: list[float], policy: Any, limit: int) -> list[Hit]:
        sa, t = self.sa, self.table
        exact = t.c.vector.cosine_distance(vector)
        rows: list[Any] = []
        if self._indexed and self._can_filter_index(con) and self._many(con, policy):
            con.execute(sa.text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
            con.execute(sa.text(f"SET LOCAL hnsw.ef_search = {min(1000, max(200, 2 * limit))}"))
            nearest = self._distance_column.cosine_distance(vector)
            found = (
                sa.select(t.c.id, t.c.payload, exact.label("distance"))
                .where(policy, t.c.vector.is_not(None))
                .order_by(nearest)
                .limit(limit)
                .subquery()
            )
            rows = con.execute(sa.select(found).order_by(found.c.distance, found.c.id)).all()
        if len(rows) < limit:
            # The index walk stops early when a filter leaves few matching rows. A short result may
            # therefore have missed some, so compare every permitted row instead.
            rows = con.execute(
                sa.select(t.c.payload, exact.label("distance"))
                .where(policy, t.c.vector.is_not(None))
                .order_by(exact + 0, t.c.id)  # an expression the HNSW index cannot serve
                .limit(limit)
            ).all()
        return [Hit(from_payload(row.payload), 1 - float(row.distance), "cosine") for row in rows]

    def _many(self, con: Any, policy: Any) -> bool:
        """Comparing a small permitted set directly is both exact and faster than the index."""
        some = self.sa.select(self.sa.literal(1)).select_from(self.table).where(policy).limit(EXACT_ROWS + 1)
        return (
            con.execute(self.sa.select(self.sa.func.count()).select_from(some.subquery())).scalar()
            > EXACT_ROWS
        )

    def _can_filter_index(self, con: Any) -> bool:
        """Before pgvector 0.8 an index search under a filter silently loses results."""
        if self._iterative is None:
            version = con.execute(
                self.sa.text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
            self._iterative = tuple(int(part) for part in (version or "0").split(".")[:2]) >= (0, 8)
        return self._iterative

    def exists(self, filters: Any) -> bool:
        policy = sql_filter(filters, self.table.c.metadata, self.config.metadata)
        with self.engine.connect() as con:
            return con.execute(self.sa.select(self.table.c.id).where(policy).limit(1)).first() is not None

    def fetch_document(
        self, document_id: str, version: str, filters: Any, limit: int, parent_id: str | None = None
    ) -> list[Chunk]:
        t = self.table
        statement = (
            self.sa.select(t.c.payload)
            .where(
                t.c.document_id == document_id,
                t.c.payload["version"].as_string() == version,
                sql_filter(filters, t.c.metadata, self.config.metadata),
            )
            .order_by(t.c.payload["chunk_index"].as_integer())
            .limit(limit)
        )
        if parent_id is not None:
            statement = statement.where(t.c.payload["parent_id"].as_string() == parent_id)
        with self.engine.connect() as con:
            return [from_payload(row.payload) for row in con.execute(statement)]

    def close(self) -> None:
        self.engine.dispose()
