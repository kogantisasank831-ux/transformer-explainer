"""Lists of people on real servers, where each database compares texts in its own way."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from configurable_rag import Config, Rag
from configurable_rag.adapters import index_name
from configurable_rag.errors import AccessDenied

from .conftest import require_env
from .test_servers import DeterministicVectors

pytestmark = pytest.mark.integration
SERVERS = {
    "elasticsearch": "RAG_TEST_ELASTICSEARCH_URL",
    "pgvector": "RAG_TEST_POSTGRES_URL",
    "qdrant": "RAG_TEST_QDRANT_URL",
    "mariadb": "RAG_TEST_MARIADB_SEARCH_URL",
}


@pytest.mark.parametrize("backend", list(SERVERS))
def test_only_named_people_find_a_document(backend: str, tmp_path: Path) -> None:
    require_env(SERVERS[backend])
    data = {
        "models": {"embed": {"model": "openai/test-vector"}},
        "storage": {
            "enabled": True,
            "backend": backend,
            "connection_env": SERVERS[backend],
            "namespace": "it_" + uuid.uuid4().hex[:12],
        },
        "embeddings": {"enabled": True, "model": "embed", "dimensions": 4},
        "ingestion": {"enabled": True},
        "retrieval": {"enabled": True, "strategy": "hybrid", "top_k": 20, "candidate_count": 50},
        "parent_expansion": {"enabled": True, "mode": "document"},
        "access": {"enabled": True, "record_field": "rfq_id", "record_pattern": "RFQ-[0-9]+"},
    }
    config = Config.model_validate(data)
    rag, store = Rag(config, tmp_path, gateway=DeterministicVectors()), None
    lists = {
        "1": ["alice", "bob"],
        "2": ["Alice"],
        "3": ["Zoë O'Neil", 'a"b\\c', "100%"],
        "4": ["x@example.com"] + [f"person{n}@example.com" for n in range(999)],
        "5": ["*"],
    }

    def add(number: str, people: list[str]) -> None:
        rag.ingest_text(
            f"Annual leave for case {number}.",
            document_id=number,
            source=number,
            metadata={"allowed_people": people, "rfq_id": f"RFQ-{number}"},
        )

    try:
        rag.initialize()
        rag.initialize()  # repeated init is safe
        store = rag.store
        for number, people in lists.items():
            add(number, people)
        people = {name for names in lists.values() for name in names[:4]} - {"*"}
        people |= {"ALICE", "alic", "alice ali", "Zoe O'Neil", "100", "1000", "_lice", "%", "a", "carol"}
        for strategy in ("keyword", "vector", "hybrid"):
            chosen = Config.model_validate(
                {**data, "retrieval": {**data["retrieval"], "strategy": strategy}}  # type: ignore[dict-item]
            )
            reader = Rag(chosen, tmp_path, store=store, gateway=DeterministicVectors())
            for person in people:
                expected = {number for number, names in lists.items() if person in names or names == ["*"]}
                hits = reader.retrieve("annual leave", scope={"user_id": person})
                assert {hit.chunk.source for hit in hits} == expected, (strategy, person)
                assert all("allowed_people" not in hit.chunk.metadata for hit in hits)
        assert rag.retrieve("leave in rfq-1", scope={"user_id": "alice"})
        for number in ("2", "99"):
            with pytest.raises(AccessDenied, match="do not have access"):
                rag.retrieve(f"leave in RFQ-{number}", scope={"user_id": "alice"})
        add("1", ["bob"])
        assert "1" not in {hit.chunk.source for hit in rag.retrieve("leave", scope={"user_id": "alice"})}
        assert "1" in {hit.chunk.source for hit in rag.retrieve("leave", scope={"user_id": "bob"})}
    finally:
        if store is not None:
            if backend == "elasticsearch":
                store.client.indices.delete(index=index_name(config))
            elif backend == "qdrant":
                store.client.delete_collection(index_name(config))
            else:
                store.table.drop(store.engine, checkfirst=True)
        rag.close()
