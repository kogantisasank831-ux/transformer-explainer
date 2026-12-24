from __future__ import annotations

import math
from pathlib import Path

import pytest

from configurable_rag import Config, Rag, load_config
from configurable_rag.config import Chunking
from configurable_rag.errors import GuardrailBlocked
from configurable_rag.extraction import extract
from configurable_rag.models import Budget, Embedder, LiteLLMGateway
from configurable_rag.splitting import TextPart, chunk_parts

from .conftest import require_env

pytestmark = pytest.mark.integration


def test_hosted_answer(tmp_path: Path) -> None:
    path = Path(require_env("RAG_TEST_MODEL_CONFIG")).resolve()
    config = load_config(path)
    assert config.generation.enabled, "Enable generation in the test profile"
    # Always isolate the test corpus from the user's real search database.
    values = config.model_dump()
    values.update(
        storage={"enabled": True, "backend": "sqlite", "path": str(tmp_path / "model.sqlite3")},
        metadata={},
        ingestion={"enabled": True},
        retrieval={"enabled": True, "strategy": "keyword"},
    )
    with Rag(Config.model_validate(values), path.parent) as rag:
        rag.initialize()
        rag.ingest_text(
            "The fictional ORCHID project allows exactly 17 days of annual leave.",
            document_id="fixture",
            source="fixture.txt",
        )
        answer = rag.ask("How many annual leave days does the ORCHID project allow?")
        assert answer.status == "answered", answer.status
        assert "17" in answer.answer and "[S1]" in answer.answer
        assert answer.sources and answer.sources[0]["source"] == "fixture.txt"
        if rag.config.confidence.enabled:
            assert answer.assessment is not None and answer.assessment.status == "assessed"
        if rag.config.structured_output.enabled:
            assert answer.structured_output is not None


def test_remote_embeddings() -> None:
    path = Path(require_env("RAG_TEST_EMBEDDING_CONFIG")).resolve()
    config = load_config(path)
    assert config.embeddings.enabled and config.embeddings.provider == "litellm"
    gateway = LiteLLMGateway(config)
    try:
        vectors = Embedder(config, gateway).encode(
            ["Annual leave policy.", "Equipment maintenance."], Budget.from_config(config)
        )
        assert len(vectors) == 2 and all(len(v) == config.embeddings.dimensions for v in vectors)
        assert all(math.isfinite(x) for vector in vectors for x in vector)
        assert vectors[0] != vectors[1]
    finally:
        gateway.close()


def test_proxy_guardrail() -> None:
    config = load_config(require_env("RAG_TEST_PROXY_CONFIG"))
    blocked_text = require_env("RAG_TEST_PROXY_BLOCK_TEXT")
    assert config.guardrails.enabled and config.guardrails.mode == "litellm_proxy"
    assert config.generation.enabled
    gateway = LiteLLMGateway(config)
    try:
        budget = Budget.from_config(config)
        with pytest.raises(GuardrailBlocked):
            gateway.call(config.generation.model, [{"role": "user", "content": blocked_text}], budget)
        assert not any(
            event.get("alias") in config.fallback.models.get(config.generation.model, [])
            for event in budget.trace
        )
    finally:
        gateway.close()


@pytest.mark.parametrize(
    "mode", ["pypdf", "pdfplumber", "pdfium", "docling", "ocr", "tesseract", "vlm", "llm"]
)
def test_pdf_extraction(mode: str) -> None:
    profile = Path(require_env("RAG_TEST_PDF_CONFIG")).resolve()
    sample = Path(require_env("RAG_TEST_PDF_" + mode.upper())).resolve()
    expected = require_env("RAG_TEST_PDF_EXPECT").casefold()
    values = load_config(profile).model_dump()
    values["ingestion"].update(
        enabled=True, file_types=["pdf"], pdf_method=mode, pdf_fallback=None, page_routing={"enabled": False}
    )
    config = Config.model_validate(values)
    gateway = LiteLLMGateway(config)
    try:
        parts = extract(
            sample, config.ingestion, gateway=gateway, budget=Budget.from_config(config), base=profile.parent
        )
        text = " ".join(p.text for p in parts).casefold()
        assert expected in text
        assert all(p.page is not None and p.page >= 1 for p in parts)
    finally:
        gateway.close()


def test_local_embedding_reranking_and_tokenizer() -> None:
    embedding_model = require_env("RAG_TEST_LOCAL_EMBEDDING")
    reranker_model = require_env("RAG_TEST_LOCAL_RERANKER")
    tokenizer_model = require_env("RAG_TEST_TOKENIZER")
    from sentence_transformers import CrossEncoder, SentenceTransformer

    embedder = SentenceTransformer(embedding_model, trust_remote_code=False)
    vectors = embedder.encode(["Annual leave policy.", "Pump maintenance."])
    assert len(vectors) == 2 and all(math.isfinite(float(x)) for row in vectors for x in row)
    reranker = CrossEncoder(reranker_model, trust_remote_code=False)
    scores = reranker.predict(
        [("leave policy", "Employees have 17 leave days."), ("leave policy", "A pump needs oil.")]
    )
    assert len(scores) == 2 and all(math.isfinite(float(x)) for x in scores)
    chunks = chunk_parts(
        [TextPart("Annual leave policy. " * 100)],
        Chunking(strategy="token", size=32, overlap=4, tokenizer=tokenizer_model),
    )
    assert len(chunks) > 1 and all(chunk.text.strip() for chunk in chunks)


def test_hosted_context(tmp_path: Path) -> None:
    """Real model compression and multi-turn resolution, isolated synthetic corpus."""
    path = Path(require_env("RAG_TEST_CONTEXT_CONFIG")).resolve()
    config = load_config(path)
    assert config.retrieved_text_summary.enabled and config.sessions.enabled
    assert config.sessions.summarisation.enabled
    values = config.model_dump()
    values.update(
        storage={"enabled": True, "backend": "sqlite", "path": str(tmp_path / "context.db")},
        metadata={},
        embeddings={"enabled": False},
        live_data={"enabled": False},
        tool_result_summary={"enabled": False},
        freshness={"enabled": False},
        ingestion={"enabled": True, "chunking": {"size": 5000, "overlap": 0}},
        retrieval={"enabled": True, "strategy": "keyword"},
        feedback={"enabled": False},
        monitoring={"enabled": False},
    )
    values["sessions"].update(
        path=str(tmp_path / "sessions.db"), scope_fields=["tenant", "user"], recent_turns=1
    )
    values["retrieved_text_summary"].update(trigger_chars=1, max_output_chars=600)
    with Rag(Config.model_validate(values), path.parent) as rag:
        rag.initialize()
        rag.ingest_text(
            "ORCHID annual leave allowance is 17 days. ORCHID annual leave requires approval by the team manager. "
            + "Unrelated equipment records mention maintenance on Tuesday. " * 30,
            document_id="fixture",
            source="fixture.txt",
        )
        scope = {"tenant": "integration", "user": "test"}
        first = rag.ask("How many annual leave days does ORCHID allow?", scope=scope, session_id="s")
        assert first.status == "answered" and "17" in first.answer
        assert first.original_sources and first.sources[0].get("compressed")
        second = rag.ask("Who approves it?", scope=scope, session_id="s")
        assert second.status == "answered" and "manager" in second.answer.casefold()
        assert any(event["event"] == "session_summarised" for event in second.trace)


def test_real_dataset() -> None:
    """Operator-provided reviewed gold data, with configured quality gates."""
    import json

    path = Path(require_env("RAG_TEST_EVAL_CONFIG")).resolve()
    dataset = Path(require_env("RAG_TEST_EVAL_DATASET")).resolve()
    scope = json.loads(require_env("RAG_TEST_EVAL_SCOPE"))
    config = load_config(path)
    assert config.evaluation.enabled and config.evaluation.minimum_scores
    with Rag(config, path.parent) as rag:
        report = rag.evaluate(dataset, scope=scope)
    assert report["cases"] > 0 and report["passed"], report
