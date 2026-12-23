from __future__ import annotations

from typing import Any

from ..config import Config
from ..filters import sql_filter
from ..types import Chunk, Hit
from .common import env, from_payload, optional, payload, rrf


class PostgresStore:
    def __init__(self, config: Config, name: str) -> None:
        sa = optional("sqlalchemy", "postgres")
        optional("psycopg", "postgres")
        pg = optional("pgvector.sqlalchemy", "postgres")
        from sqlalchemy.dialects.postgresql import JSONB

        url = sa.engine.make_url(env(config.storage.connection_env))
        if url.drivername not in ("postgresql", "postgresql+psycopg"):
            from ..errors import ConfigurationError

            raise ConfigurationError("pgvector requires a PostgreSQL psycopg URL")
        self.config, self.name, self.sa = config, name, sa
        self.engine = sa.create_engine(
            url.set(drivername="postgresql+psycopg"),
            pool_pre_ping=True,
            connect_args={
                "connect_timeout": int(config.storage.timeout_seconds),
                "options": f"-c statement_timeout={int(config.storage.timeout_seconds * 1000)}",
            },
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
            columns.append(sa.Column("vector", pg.Vector(config.embeddings.dimensions)))
        self.table = sa.Table(name, metadata, *columns)
        self.metadata = metadata

    def initialize(self) -> None:
        # DBA must install CREATE EXTENSION vector separately; no privilege escalation here.
        self.metadata.create_all(self.engine)
        with self.engine.begin() as con:
            con.execute(
                self.sa.text(
                    f"CREATE INDEX IF NOT EXISTS {self.name}_fts "
                    f"ON {self.name} USING gin(to_tsvector('simple', text))"
                )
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
                distance = t.c.vector.cosine_distance(vector)
                stmt = (
                    sa.select(t.c.payload, (1 - distance).label("score"))
                    .where(policy, t.c.vector.is_not(None))
                    .order_by(distance, t.c.id)
                    .limit(limit)
                )
                lists.append(
                    [Hit(from_payload(row.payload), float(row.score), "cosine") for row in con.execute(stmt)]
                )
        return rrf(lists, limit) if strategy == "hybrid" else lists[0]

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
