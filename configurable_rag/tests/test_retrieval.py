from __future__ import annotations

from pathlib import Path

import pytest

from configurable_rag import Condition, Group, Rag
from configurable_rag.errors import AccessDenied, ConfigurationError, DocumentError
from configurable_rag.splitting import recursive_split


def test_scope_filters_before_ranking(corpus: Rag) -> None:
    hits = corpus.retrieve("annual leave", scope={"tenant": "A"})
    assert hits and all(h.chunk.metadata["tenant"] == "A" for h in hits)
    assert "20 days" in hits[0].chunk.text and "99" not in hits[0].chunk.text


def test_missing_scope_fails(corpus: Rag) -> None:
    with pytest.raises(AccessDenied):
        corpus.retrieve("annual leave")


def test_user_cannot_override_scope(corpus: Rag) -> None:
    bypass = Group(
        op="or", conditions=[Condition(field="tenant", value="B"), Condition(field="year", value=1900)]
    )
    assert corpus.retrieve("leave", scope={"tenant": "A"}, filters=bypass) == []


def test_numeric_filter(corpus: Rag) -> None:
    assert corpus.retrieve(
        "leave", scope={"tenant": "A"}, filters=Condition(field="year", op="gte", value=2026)
    )
    assert not corpus.retrieve(
        "leave", scope={"tenant": "A"}, filters=Condition(field="year", op="gte", value=2027)
    )


@pytest.mark.parametrize(
    "condition",
    [
        Condition(field="oops", value=1),
        Condition(field="year", value="2026"),
        Condition(field="tenant", op="gt", value="A"),
    ],
)
def test_invalid_filters_rejected(corpus: Rag, condition: Condition) -> None:
    with pytest.raises(ConfigurationError):
        corpus.retrieve("leave", scope={"tenant": "A"}, filters=condition)


def test_reingest_replaces_old_chunks_and_other_tenant_unchanged(corpus: Rag, tmp_path: Path) -> None:
    path = tmp_path / "new.txt"
    path.write_text("Annual leave is now 25 days.")
    first = corpus.ingest(path, metadata={"year": 2026}, scope={"tenant": "A"}, document_id="policy")
    second = corpus.ingest(path, metadata={"year": 2026}, scope={"tenant": "A"}, document_id="policy")
    assert first["version"] == second["version"]
    assert len(corpus.retrieve("leave", scope={"tenant": "A"})) == 1
    assert "99 days" in corpus.retrieve("leave", scope={"tenant": "B"})[0].chunk.text
    corpus.delete("policy", scope={"tenant": "A"})
    assert not corpus.retrieve("leave", scope={"tenant": "A"})
    assert corpus.retrieve("leave", scope={"tenant": "B"})


def test_metadata_scope_conflict(corpus: Rag, tmp_path: Path) -> None:
    path = tmp_path / "x.txt"
    path.write_text("hello")
    with pytest.raises(AccessDenied):
        corpus.ingest(path, metadata={"tenant": "B"}, scope={"tenant": "A"})


def test_failed_extraction_retains_old_version(corpus: Rag, tmp_path: Path) -> None:
    path = tmp_path / "bad.txt"
    path.write_bytes(b"\xff")
    with pytest.raises(DocumentError):
        corpus.ingest(path, scope={"tenant": "A"}, document_id="policy")
    assert "20 days" in corpus.retrieve("leave", scope={"tenant": "A"})[0].chunk.text


def test_chunk_boundaries_and_progress() -> None:
    text = "alpha beta gamma.\n\n" * 100
    chunks = recursive_split(text, 100, 20)
    assert len(chunks) > 1 and max(map(len, chunks)) <= 100
    assert all(c.strip() for c in chunks)
    assert len(recursive_split("x" * 100, 20, 19)) < 100


def test_semantic_chunking_groups_related_paragraphs() -> None:
    from configurable_rag.config import Chunking
    from configurable_rag.splitting import TextPart, chunk_parts

    class Encoder:
        def encode(self, texts, budget):
            return [[1, 0], [1, 0], [0, 1]]

    result = chunk_parts(
        [TextPart("Leave policy.\n\nLeave approvals.\n\nTravel invoices.", page=3)],
        Chunking(strategy="semantic", size=100, overlap=0),
        Encoder(),
    )
    assert len(result) == 2 and "Leave approvals" in result[0].text and result[1].page == 3


def test_embedding_changes_get_a_new_index(base_config: dict) -> None:
    from configurable_rag import Config
    from configurable_rag.adapters import index_name

    base_config.update(
        {
            "models": {"embed": {"model": "openai/model-a"}},
            "embeddings": {"enabled": True, "model": "embed", "dimensions": 3},
        }
    )
    a = index_name(Config.model_validate(base_config))
    base_config["models"]["embed"]["model"] = "openai/model-b"
    b = index_name(Config.model_validate(base_config))
    assert a != b
