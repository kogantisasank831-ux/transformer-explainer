from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import pytest

from configurable_rag import Condition, Config, Group, Rag
from configurable_rag.adapters import index_name
from configurable_rag.errors import AccessDenied, IntegrationError
from configurable_rag.models import Budget
from configurable_rag.types import CallResult

from .conftest import require_env

pytestmark = pytest.mark.integration


class DeterministicVectors:
    """Test database vector mechanics without calling a paid embedding model."""

    def embed(self, alias: str, texts: list[str], budget: Budget) -> list[list[float]]:
        budget.consume(alias, "test_embedding")
        return [[1.0, 0.1, 0.0, 0.0] if "leave" in text.lower() else [0.0, 0.0, 1.0, 0.1] for text in texts]

    def call(self, alias: str, messages: list[dict[str, Any]], budget: Budget) -> CallResult:
        raise AssertionError("Database test must not call an LLM")

    def close(self) -> None:
        pass


@pytest.mark.parametrize("backend", ["elasticsearch", "pgvector", "qdrant", "mariadb"])
def test_search_backend(backend: str, tmp_path: Path) -> None:
    variable = {
        "elasticsearch": "RAG_TEST_ELASTICSEARCH_URL",
        "pgvector": "RAG_TEST_POSTGRES_URL",
        "qdrant": "RAG_TEST_QDRANT_URL",
        "mariadb": "RAG_TEST_MARIADB_SEARCH_URL",
    }[backend]
    require_env(variable)
    data = {
        "models": {"embed": {"model": "openai/test-vector"}},
        "storage": {
            "enabled": True,
            "backend": backend,
            "connection_env": variable,
            "namespace": "it_" + uuid.uuid4().hex[:12],
        },
        "embeddings": {"enabled": True, "model": "embed", "dimensions": 4},
        "ingestion": {"enabled": True, "chunking": {"size": 100, "overlap": 10}},
        "retrieval": {"enabled": True, "strategy": "hybrid", "top_k": 3, "candidate_count": 10},
        "parent_expansion": {"enabled": True, "mode": "document", "max_chunks": 20},
        "metadata": {
            "fields": {
                "tenant": {"type": "string", "required": True},
                "year": {"type": "integer", "operators": ["eq", "gte"]},
                "date": {"type": "date", "operators": ["eq", "gte"]},
            },
            "scope_fields": ["tenant"],
        },
    }
    cfg = Config.model_validate(data)
    rag = Rag(cfg, tmp_path, gateway=DeterministicVectors())
    store = None
    try:
        rag.initialize()
        store = rag.store
        rag.ingest_text(
            "Annual leave allowance is 20 days. " + "Manager approval is required. " * 10,
            document_id="policy",
            source="policy",
            metadata={"year": 2026, "date": "2026-09-28"},
            scope={"tenant": "A"},
        )
        rag.ingest_text(
            "Annual leave allowance is 99 days. Private tenant policy.",
            document_id="policy",
            source="policy",
            metadata={"year": 2025, "date": "2025-09-28"},
            scope={"tenant": "B"},
        )
        policy = Group(
            op="and",
            conditions=[
                Condition(field="year", op="gte", value=2026),
                Condition(field="date", op="gte", value="2026-01-01"),
            ],
        )
        for strategy in ("keyword", "vector", "hybrid"):
            selected = cfg.model_dump()
            selected["retrieval"]["strategy"] = strategy
            query = Rag(
                Config.model_validate(selected), tmp_path, store=store, gateway=DeterministicVectors()
            )
            hits = query.retrieve("annual leave", scope={"tenant": "A"}, filters=policy)
            assert hits and all(hit.chunk.metadata["tenant"] == "A" for hit in hits)
            assert "20 days" in hits[0].chunk.text and "99 days" not in hits[0].chunk.text
            assert len(hits[0].expanded_chunk_ids) > 1
        assert not rag.retrieve("leave", scope={"tenant": "A"}, filters=Condition(field="tenant", value="B"))
        with pytest.raises(AccessDenied):
            rag.retrieve("leave")
        for _ in range(2):
            rag.ingest_text(
                "Annual leave allowance is now 25 days.",
                document_id="policy",
                source="policy",
                metadata={"year": 2026, "date": "2026-09-28"},
                scope={"tenant": "A"},
            )
        hits = rag.retrieve("leave", scope={"tenant": "A"})
        assert len(hits) == 1 and "25 days" in hits[0].chunk.text and "20 days" not in hits[0].chunk.text
        # A natural question matches chunks that contain only some of its words.
        keyword = cfg.model_dump()
        keyword["retrieval"]["strategy"] = "keyword"
        question = Rag(Config.model_validate(keyword), tmp_path, store=store, gateway=DeterministicVectors())
        hits = question.retrieve("How many days of annual leave do we get?", scope={"tenant": "A"})
        assert hits and "25 days" in hits[0].chunk.text
        rag.initialize()  # repeated init is safe
        rag.delete("policy", scope={"tenant": "A"})
        assert not rag.retrieve("leave", scope={"tenant": "A"})
        assert "99 days" in rag.retrieve("leave", scope={"tenant": "B"})[0].chunk.text
    finally:
        if store is not None:
            if backend == "elasticsearch":
                store.client.indices.delete(index=index_name(cfg))
            elif backend == "qdrant":
                store.client.delete_collection(index_name(cfg))
            else:
                store.table.drop(store.engine, checkfirst=True)
        rag.close()


@pytest.mark.parametrize("dialect", ["postgresql", "mysql", "mariadb"])
def test_live_sql(dialect: str, tmp_path: Path) -> None:
    variable = {
        "postgresql": "RAG_TEST_POSTGRES_URL",
        "mysql": "RAG_TEST_MYSQL_URL",
        "mariadb": "RAG_TEST_MARIADB_URL",
    }[dialect]
    url = require_env(variable)
    import sqlalchemy as sa

    name = "it_" + uuid.uuid4().hex[:12]
    family = "postgresql" if dialect == "postgresql" else "mysql"
    driver = "postgresql+psycopg" if family == "postgresql" else "mysql+pymysql"
    engine = sa.create_engine(sa.engine.make_url(url).set(drivername=driver))
    try:
        with engine.begin() as con:
            con.exec_driver_sql(
                f"CREATE TABLE {name} (id INTEGER PRIMARY KEY, tenant VARCHAR(16), value INTEGER)"
            )
            con.execute(
                sa.text(f"INSERT INTO {name} VALUES (:id,:tenant,:value)"),
                [
                    {"id": 1, "tenant": "A", "value": 10},
                    {"id": 2, "tenant": "A", "value": 20},
                    {"id": 3, "tenant": "B", "value": 99},
                ],
            )
        (tmp_path / "read.sql").write_text(f"SELECT id, value FROM {name} WHERE tenant=:tenant ORDER BY id")
        readonly = (
            "SELECT current_setting('transaction_read_only') AS readonly"
            if family == "postgresql"
            else "SELECT @@tx_read_only AS readonly"
            if dialect == "mariadb"
            else "SELECT @@transaction_read_only AS readonly"
        )
        (tmp_path / "readonly.sql").write_text(readonly)
        (tmp_path / "timeout.sql").write_text(
            "SELECT pg_sleep(2)"
            if family == "postgresql"
            else f"SELECT SLEEP(2) AS elapsed FROM {name} LIMIT 1"
            if dialect == "mariadb"
            # MySQL's SLEEP returns 1 when interrupted instead of failing, so use real work.
            else "SELECT COUNT(*) AS n FROM information_schema.collations a, information_schema.collations b, "
            "information_schema.collations c, information_schema.collations d"
        )
        config = Config.model_validate(
            {
                "live_data": {
                    "enabled": True,
                    "sources": {"db": {"dialect": family, "connection_env": variable}},
                    "tools": {
                        "read": {
                            "source": "db",
                            "description": "scoped fixture",
                            "query_file": "read.sql",
                            "max_rows": 1,
                            "parameters": {"tenant": {"type": "string", "source": "scope"}},
                        },
                        "readonly": {
                            "source": "db",
                            "description": "transaction mode",
                            "query_file": "readonly.sql",
                        },
                        "timeout": {
                            "source": "db",
                            "description": "timeout check",
                            "query_file": "timeout.sql",
                            "timeout_seconds": 1,
                        },
                    },
                }
            }
        )
        with Rag(config, tmp_path) as rag:
            result = rag.query_tool("read", {}, scope={"tenant": "A"})
            assert result["rows"] == [{"id": 1, "value": 10}] and result["truncated"]
            assert rag.query_tool("readonly", {})["rows"][0]["readonly"] in ("on", 1)
            with pytest.raises(AccessDenied):
                rag.query_tool("read", {})
            with pytest.raises(IntegrationError):
                rag.query_tool("timeout", {})
        # Exercise the same real source through the database-to-index pipeline.
        data = config.model_dump()
        data.update(
            storage={"enabled": True, "path": "sync.sqlite3"},
            ingestion={"enabled": True},
            retrieval={"enabled": True},
            metadata={"fields": {"tenant": {"type": "string", "required": True}}, "scope_fields": ["tenant"]},
            db_ingestion={
                "enabled": True,
                "jobs": {
                    "rows": {
                        "tool": "read",
                        "id_column": "id",
                        "text_columns": ["value"],
                        "delete_missing": True,
                    }
                },
            },
        )
        data["live_data"]["tools"]["read"]["max_rows"] = 10
        with Rag(Config.model_validate(data), tmp_path) as rag:
            rag.initialize()
            assert rag.sync_database("rows", scope={"tenant": "A"})["upserted"] == 2
            with engine.begin() as con:
                con.execute(sa.text(f"DELETE FROM {name} WHERE id=:id"), {"id": 1})
            assert rag.sync_database("rows", scope={"tenant": "A"})["deleted"] == 1
    finally:
        with engine.begin() as con:
            con.exec_driver_sql(f"DROP TABLE IF EXISTS {name}")
        engine.dispose()


@pytest.mark.parametrize("backend", ["pgvector", "mariadb"])
def test_vector_index_never_hides_rows_of_a_small_tenant(
    backend: str, tmp_path: Path, monkeypatch: Any
) -> None:
    """An index walk that stops early must not lose permitted rows."""
    variable = "RAG_TEST_POSTGRES_URL" if backend == "pgvector" else "RAG_TEST_MARIADB_SEARCH_URL"
    require_env(variable)
    import random

    import sqlalchemy as sa

    from configurable_rag.adapters import mariadb, postgres
    from configurable_rag.types import Chunk

    adapter = postgres if backend == "pgvector" else mariadb
    monkeypatch.setattr(adapter, "EXACT_ROWS", 0)  # always try the index first
    config = Config.model_validate(
        {
            "models": {"embed": {"model": "openai/test-vector"}},
            "storage": {"enabled": True, "backend": backend, "connection_env": variable},
            "embeddings": {"enabled": True, "model": "embed", "dimensions": 8},
            "metadata": {
                "fields": {"tenant": {"type": "string", "required": True}},
                "scope_fields": ["tenant"],
            },
        }
    )
    kind = postgres.PostgresStore if backend == "pgvector" else mariadb.MariaDBStore
    store = kind(config, "it_" + uuid.uuid4().hex[:12])
    draw = random.Random(1)
    try:
        store.initialize()
        for tenant, count, centre in (("big", 3000, 1.0), ("small", 5, -1.0)):
            chunks = [
                Chunk(
                    id=f"{tenant}{i}",
                    document_id=tenant,
                    text="t",
                    source="s",
                    metadata={"tenant": tenant},
                    vector=tuple(centre + draw.gauss(0, 0.3) for _ in range(8)),
                )
                for i in range(count)
            ]
            store.replace(tenant, chunks, None)
        with store.engine.begin() as con:
            con.execute(sa.text(f"ANALYZE {'TABLE ' if backend == 'mariadb' else ''}{store.name}"))
        listing = (
            f"SELECT indexname FROM pg_indexes WHERE tablename = '{store.name}'"
            if backend == "pgvector"
            else f"SELECT index_name FROM information_schema.statistics WHERE table_name = '{store.name}'"
        )
        with store.engine.connect() as con:
            names = set(con.scalars(sa.text(listing)))
        scope = f"{store.name}_{'scope0' if backend == 'pgvector' else 'f0'}"
        assert {f"{store.name}_hnsw", scope} <= names
        # The question points at the big tenant, so the small tenant's rows are the farthest in the index.
        hits = store.search("", [1.0] * 8, Condition(field="tenant", value="small"), "vector", 20)
        assert {hit.chunk.id for hit in hits} == {f"small{i}" for i in range(5)}
        assert [hit.score for hit in hits] == sorted((hit.score for hit in hits), reverse=True)
        assert len(store.search("", [1.0] * 8, Condition(field="tenant", value="big"), "vector", 20)) == 20
    finally:
        with store.engine.begin() as con:
            con.execute(sa.text(f"DROP TABLE IF EXISTS {store.name}"))
        store.close()
