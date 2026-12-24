"""Regression tests for the defects fixed in 0.4.1, plus the limits those fixes must keep."""

from __future__ import annotations

import json
import logging
import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from configurable_rag import Condition, Config, Rag
from configurable_rag.config import Chunking
from configurable_rag.errors import BudgetExceeded, ConfigurationError, IntegrationError
from configurable_rag.filters import typed
from configurable_rag.live import LiveTools
from configurable_rag.models import Budget, LiteLLMGateway
from configurable_rag.splitting import TextPart, chunk_parts
from configurable_rag.types import CallResult, Chunk


class Recorder:
    """Returns one fixed response and keeps every prompt."""

    def __init__(self, response: str = "20 days [S1]") -> None:
        self.response = response
        self.prompts: list[list[dict[str, Any]]] = []

    def call(self, alias: str, messages: list[dict[str, Any]], budget: Budget) -> CallResult:
        budget.consume(alias, "test_completion")
        self.prompts.append(messages)
        return CallResult(self.response, alias)

    def embed(self, alias: str, texts: list[str], budget: Budget) -> list[list[float]]:
        budget.consume(alias, "test_embedding")
        return [[1.0, 0.0] for _ in texts]

    def close(self) -> None:
        pass


def make(tmp_path: Path, gateway: Any = None, **settings: Any) -> Rag:
    values: dict[str, Any] = {
        "models": {"m": {"model": "openai/test"}},
        "storage": {"enabled": True, "path": "index.db"},
        "ingestion": {"enabled": True},
        "retrieval": {"enabled": True},
        "generation": {"enabled": True, "model": "m"},
        **settings,
    }
    rag = Rag(Config.model_validate(values), tmp_path, gateway=gateway or Recorder())
    rag.initialize()
    return rag


def test_large_document_embeds_within_default_limits(tmp_path: Path) -> None:
    rag = make(tmp_path, embeddings={"enabled": True, "model": "m", "dimensions": 2})
    result = rag.ingest_text("Annual leave policy sentence. " * 11000, document_id="d", source="s")
    assert result["chunks"] > 256  # more than the 8 default calls x 32 texts
    assert result["model_calls"] > rag.config.limits.max_total_model_calls


def test_ingestion_still_limits_other_model_calls(tmp_path: Path) -> None:
    guard = {"enabled": True, "provider": "llm", "model": "m"}
    rag = make(
        tmp_path,
        Recorder('{"unsafe":false,"risk_score":0}'),
        embeddings={"enabled": True, "model": "m", "dimensions": 2},
        guardrails={"enabled": True, "injection_detection": guard},
    )
    with pytest.raises(BudgetExceeded):
        rag.ingest_text("word " * 8000, document_id="d", source="s")


@pytest.mark.parametrize("answer", ["20 days [S1, S2].", "20 days [S1; S2]", "20 days [S1][S2]"])
def test_grouped_citations_are_accepted(tmp_path: Path, answer: str) -> None:
    rag = make(tmp_path, Recorder(answer))
    rag.ingest_text("annual leave is 20 days", document_id="a", source="a")
    rag.ingest_text("annual leave needs approval", document_id="b", source="b")
    assert rag.ask("annual leave").status == "answered"


def test_grouped_citation_with_unknown_source_is_rejected(tmp_path: Path) -> None:
    rag = make(tmp_path, Recorder("20 days [S1, S9]"))
    rag.ingest_text("annual leave is 20 days", document_id="a", source="a")
    assert rag.ask("annual leave").status == "insufficient_evidence"


def test_prompt_keeps_real_characters_and_omits_internal_fields(tmp_path: Path) -> None:
    gateway = Recorder()
    rag = make(tmp_path, gateway)
    rag.ingest_text("वार्षिक छुट्टी बीस दिन है", document_id="a", source="नीति.md")
    answer = rag.ask("वार्षिक छुट्टी")
    prompt = gateway.prompts[0][1]["content"]
    assert "वार्षिक छुट्टी बीस दिन है" in prompt and "\\u" not in prompt
    assert set(json.loads(prompt)["evidence"][0]) == {"id", "kind", "text", "source"}
    assert {"chunk_id", "version", "score"} <= set(answer.sources[0])  # callers still get everything


def test_guard_checks_returned_chunks_once(tmp_path: Path) -> None:
    make(tmp_path).close()
    plain = make(tmp_path)
    for i in range(20):
        plain.ingest_text(f"annual leave rule {i}", document_id=str(i), source="a")
    gateway = Recorder('{"unsafe":false,"risk_score":0}')
    guard = {"enabled": True, "provider": "llm", "model": "m"}
    rag = make(tmp_path, gateway, guardrails={"enabled": True, "injection_detection": guard})
    rag.ask("annual leave")
    # one question + five returned chunks + one answer
    assert len(gateway.prompts) == 7


def test_storage_outage_is_reported_not_raised(tmp_path: Path, caplog: Any) -> None:
    class Down:
        def search(self, *args: Any) -> Any:
            raise ConnectionError("http://user:secret@db")

        def close(self) -> None:
            pass

    rag = make(tmp_path)
    rag._store = Down()
    with caplog.at_level(logging.WARNING, "configurable_rag"):
        assert rag.ask("leave").status == "source_unavailable"
    with pytest.raises(IntegrationError, match="ConnectionError") as error:
        rag.retrieve("leave")
    assert "secret" not in str(error.value) and "secret" not in caplog.text
    assert caplog.records[0].error_type == "ConnectionError"


def test_search_before_init_says_what_to_do(tmp_path: Path) -> None:
    config = Config.model_validate({"storage": {"enabled": True}, "retrieval": {"enabled": True}})
    with pytest.raises(ConfigurationError, match="run init"):
        Rag(config, tmp_path).retrieve("leave")


def test_index_from_0_4_0_is_migrated(tmp_path: Path) -> None:
    rag = make(tmp_path)
    rag.ingest_text("Annual leave is 20 days.", document_id="a", source="policy.md")
    path = tmp_path / "index.db"
    chunk = rag.retrieve("leave")[0].chunk
    with sqlite3.connect(path) as con:
        for table in ("rag_chunks", "rag_terms", "rag_vectors"):
            con.execute(f"DROP TABLE {table}")
        con.execute(
            "CREATE TABLE chunks (namespace TEXT, id TEXT, document_id TEXT, payload TEXT NOT NULL, "
            "PRIMARY KEY(namespace,id))"
        )
        con.execute(
            "INSERT INTO chunks VALUES (?,?,?,?)",
            (rag.store.namespace, chunk.id, chunk.document_id, json.dumps(chunk.__dict__)),
        )
    con.close()
    reopened = Rag(rag.config, tmp_path)  # no init needed
    assert [hit.chunk for hit in reopened.retrieve("leave")] == [chunk]
    reopened.delete("a")
    assert reopened.retrieve("leave") == []


def test_sqlite_ranking_ignores_documents_outside_filter(tmp_path: Path) -> None:
    from configurable_rag.adapters.sqlite import SQLiteStore

    store = SQLiteStore(tmp_path / "s.db", "n")
    store.initialize()
    store.replace("a", [Chunk("a1", "a", "leave policy", "a", {"t": "A"}, vector=(1.0, 0.0))], None)
    only_a = Condition(field="t", value="A")
    before = store.search("leave", [1.0, 0.0], only_a, "keyword", 5)
    store.replace("b", [Chunk(f"b{i}", "b", "leave " * 9, "b", {"t": "B"}) for i in range(9)], None)
    assert store.search("leave", [1.0, 0.0], only_a, "keyword", 5) == before
    store.delete("b", None)
    with sqlite3.connect(store.path) as con:
        assert con.execute("SELECT COUNT(*) FROM rag_terms").fetchone()[0] == 2
    con.close()


def test_token_chunks_do_not_repeat_the_tail(monkeypatch: Any) -> None:
    class Tokenizer:
        def encode(self, text: str, add_special_tokens: bool = False) -> list[str]:
            return text.split()

        def decode(self, ids: list[str], skip_special_tokens: bool = True) -> str:
            return " ".join(ids)

    auto = SimpleNamespace(from_pretrained=lambda *a, **k: Tokenizer())
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(AutoTokenizer=auto))
    config = Chunking(strategy="token", size=32, overlap=4, tokenizer="x")

    def sizes(count: int) -> list[int]:
        text = " ".join(str(i) for i in range(count))
        return [len(part.text.split()) for part in chunk_parts([TextPart(text)], config)]

    assert sizes(3) == [3] and sizes(32) == [32]
    assert sizes(33) == [32, 5] and sizes(60) == [32, 32]


def test_code_comments_are_not_headings() -> None:
    config = Chunking(strategy="structure", size=500, overlap=0)
    text = "# Setup\n```bash\n# install\npip install x\n```\n## Next\nDone."
    assert [part.section for part in chunk_parts([TextPart(text)], config)] == ["Setup", "Next"]
    unclosed = "```\ncode\n# Real heading\ntext"
    assert chunk_parts([TextPart(unclosed)], config)[-1].section == "Real heading"
    assert chunk_parts([TextPart("#hashtag text")], config)[0].section is None


@pytest.mark.parametrize("value", ["20260928", "2026-W39-1"])
def test_only_sortable_dates_are_accepted(value: str) -> None:
    with pytest.raises(ConfigurationError):
        typed(value, "date")
    assert typed("2026-09-28", "date") == "2026-09-28"


def test_escaped_colon_in_sql_template(tmp_path: Path) -> None:
    (tmp_path / "q.sql").write_text(r"SELECT to_char(now(),'HH24\:MI') AS t WHERE :tenant = 'A'")
    tool = {
        "source": "db",
        "description": "d",
        "query_file": "q.sql",
        "parameters": {"tenant": {"type": "string"}},
    }
    source = {"dialect": "postgresql", "connection_env": "DB"}
    live = {"enabled": True, "sources": {"db": source}, "tools": {"t": tool}}
    LiveTools(Config.model_validate({"live_data": live}), tmp_path)


def test_non_ascii_api_key_is_unauthorized(tmp_path: Path, monkeypatch: Any) -> None:
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    monkeypatch.setenv("KEY", "secret")
    path = tmp_path / "rag.yaml"
    path.write_text("api: {enabled: true, api_key_env: KEY}\n")
    client = TestClient(create_app(path), raise_server_exceptions=False)
    assert client.get("/health", headers={"Authorization": b"Bearer caf\xe9"}).status_code == 401


def test_temperature_can_be_omitted_and_failures_are_diagnosable(caplog: Any) -> None:
    sent: list[dict[str, Any]] = []

    class BadRequest(Exception):
        status_code = 400

    class Router:
        def completion(self, **kwargs: Any) -> Any:
            sent.append(kwargs)
            raise BadRequest("prompt text that must not be logged")

    config = Config.model_validate(
        {"models": {"reasoning": {"model": "openai/x", "temperature": None}, "usual": {"model": "openai/x"}}}
    )
    gateway = LiteLLMGateway(config)
    gateway.sdk = SimpleNamespace()
    gateway.routers = {"reasoning": Router(), "usual": Router()}
    budget = Budget.from_config(config)
    for alias in ("reasoning", "usual"):
        with pytest.raises(IntegrationError):
            gateway.call(alias, [{"role": "user", "content": "q"}], budget)
    assert "temperature" not in sent[0] and sent[1]["temperature"] == 0
    assert budget.trace[-1] == {
        "event": "model_error",
        "alias": "usual",
        "error_type": "BadRequest",
        "status_code": 400,
    }
    assert caplog.records[-1].status_code == 400 and "prompt text" not in caplog.text


def test_elasticsearch_bulk_is_batched(monkeypatch: Any) -> None:
    from configurable_rag.adapters.elasticsearch import ElasticsearchStore

    monkeypatch.setenv("ES", "http://127.0.0.1:1")
    config = Config.model_validate(
        {"storage": {"enabled": True, "backend": "elasticsearch", "connection_env": "ES"}}
    )
    store = ElasticsearchStore(config, "n")
    sizes: list[int] = []

    def bulk(operations: list[Any], refresh: str) -> dict[str, bool]:
        sizes.append(len(operations))
        return {"errors": False}

    store.client = SimpleNamespace(bulk=bulk, delete_by_query=lambda **_: None)
    store.replace("d", [Chunk(str(i), "d", "text", "s") for i in range(600)], None)
    assert sizes == [500, 500, 200]
