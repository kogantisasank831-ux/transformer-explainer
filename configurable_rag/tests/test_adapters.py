from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from configurable_rag import Condition, Config, Group, Rag
from configurable_rag.adapters.common import rrf
from configurable_rag.adapters.qdrant import QdrantStore
from configurable_rag.errors import BudgetExceeded, ConfigurationError, IntegrationError
from configurable_rag.filters import elastic_filter, sql_filter
from configurable_rag.models import Budget, LiteLLMGateway
from configurable_rag.types import Chunk, Hit


def test_qdrant_real_local_client_scope_and_replace(tmp_path: Path, base_config: dict, monkeypatch) -> None:
    import qdrant_client

    original = qdrant_client.QdrantClient
    client = original(location=":memory:")
    monkeypatch.setattr(qdrant_client, "QdrantClient", lambda **kwargs: client)
    monkeypatch.setenv("QDRANT_URL", "http://unused")
    base_config["storage"] = {"enabled": True, "backend": "qdrant", "connection_env": "QDRANT_URL"}
    cfg = Config.model_validate(base_config)
    store = QdrantStore(cfg, "test")
    with Rag(cfg, tmp_path, store=store) as rag:
        rag.initialize()
        p = tmp_path / "x.txt"
        p.write_text("Annual leave is 20 days.")
        rag.ingest(p, metadata={"year": 2026}, scope={"tenant": "A"})
        p.write_text("Annual leave is 99 days.")
        rag.ingest(p, metadata={"year": 2025}, scope={"tenant": "B"})
        assert "20 days" in rag.retrieve("leave", scope={"tenant": "A"})[0].chunk.text
        assert not rag.retrieve("leave", scope={"tenant": "A"}, filters=Condition(field="tenant", value="B"))
        p.write_text("Annual leave is 25 days.")
        rag.ingest(p, metadata={"year": 2026}, scope={"tenant": "A"})
        hits = rag.retrieve("leave", scope={"tenant": "A"})
        assert len(hits) == 1 and "25 days" in hits[0].chunk.text
        rag.delete("x.txt", scope={"tenant": "A"})
        assert not rag.retrieve("leave", scope={"tenant": "A"})
        assert rag.retrieve("leave", scope={"tenant": "B"})


def test_elastic_boolean_translation() -> None:
    condition = Group(
        op="and",
        conditions=[
            Condition(field="tenant", value="A"),
            Group(
                op="or",
                conditions=[
                    Condition(field="year", op="gte", value=2026),
                    Condition(field="year", value=2020),
                ],
            ),
        ],
    )
    query = elastic_filter(condition)
    assert query["bool"]["filter"][0] == {"term": {"metadata.tenant": "A"}}
    assert query["bool"]["filter"][1]["bool"]["minimum_should_match"] == 1


def test_postgres_filter_binds_untrusted_values(base_config: dict) -> None:
    from sqlalchemy import Column, MetaData, Table, select
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.dialects.postgresql import JSONB

    t = Table("chunks", MetaData(), Column("metadata", JSONB))
    attack = "A' OR 1=1 --"
    expr = sql_filter(
        Condition(field="tenant", value=attack), t.c.metadata, Config.model_validate(base_config).metadata
    )
    compiled = select(t).where(expr).compile(dialect=postgresql.dialect())
    assert attack not in str(compiled) and attack in compiled.params.values()


def test_rrf_does_not_add_raw_incompatible_scores() -> None:
    a = Hit(Chunk("a", "doc", "a", "x"), 900, "bm25")
    b = Hit(Chunk("b", "doc", "b", "x"), 0.9, "cosine")
    hits = rrf([[a, b], [b, a]], 2)
    assert hits[0].score == hits[1].score and hits[0].score_type == "rrf"


@pytest.fixture
def model_server(monkeypatch):
    # Loopback fixture must not use the execution environment's external SOCKS proxy.
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    calls: list[str] = []
    mode = {"primary_status": 429, "requests": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def do_POST(self) -> None:
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            mode["requests"].append(request)
            model = request["model"]
            calls.append(model)
            status = mode["primary_status"] if model == "primary" else 200
            if status != 200:
                body = {
                    "error": {
                        "message": "test error",
                        "type": "rate_limit_error" if status == 429 else "invalid_request_error",
                        "code": "rate_limit_exceeded" if status == 429 else "invalid_api_key",
                    }
                }
            else:
                body = {
                    "id": "test",
                    "object": "chat.completion",
                    "created": 1,
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": "ok"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 1, "total_tokens": 6},
                }
            if request.get("stream"):
                self.stream(request)
                return
            encoded = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def stream(self, request: dict[str, Any]) -> None:
            """An answer in pieces. A cut answer ends after the first, without an error or a finish reason."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            parts: list[tuple[dict[str, str], str | None]] = [
                ({"role": "assistant", "content": "The warranty is 2 years"}, None),
                ({"content": ", but it excludes water damage"}, None),
                ({}, "stop"),
            ]
            for delta, finish in parts[:1] if mode.get("cut") else parts:
                chunk = {
                    "id": "test",
                    "object": "chat.completion.chunk",
                    "created": 1,
                    "model": request["model"],
                    "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
                }
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("TEST_LLM_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("TEST_LLM_KEY", "test")
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    yield calls, mode
    server.shutdown()
    server.server_close()
    thread.join()


def gateway_config(**extra) -> Config:
    return Config.model_validate(
        {
            "models": {
                name: {
                    "model": f"openai/{name}",
                    "api_base_env": "TEST_LLM_URL",
                    "api_key_env": "TEST_LLM_KEY",
                }
                for name in ["primary", "backup"]
            },
            **extra,
        }
    )


def test_real_litellm_fallback_dispatches_exactly_twice(model_server) -> None:
    cfg = gateway_config(fallback={"enabled": True, "models": {"primary": ["backup"]}})
    gateway = LiteLLMGateway(cfg)
    budget = Budget.from_config(cfg)
    try:
        response = gateway.call("primary", [{"role": "user", "content": "hello"}], budget)
        assert response.model == "backup" and response.text == "ok"
        assert budget.calls == 2 and model_server[0] == ["primary", "backup"]
    finally:
        gateway.close()


def test_real_litellm_no_hidden_retries_when_disabled(model_server) -> None:
    cfg = gateway_config()
    gateway = LiteLLMGateway(cfg)
    with pytest.raises(IntegrationError):
        gateway.call("primary", [{"role": "user", "content": "hello"}], Budget.from_config(cfg))
    assert model_server[0] == ["primary"]
    gateway.close()


def test_real_litellm_retry_and_fallback_share_budget(model_server) -> None:
    cfg = gateway_config(
        retry={"enabled": True, "attempts": 1, "backoff_seconds": 0.0},
        fallback={"enabled": True, "models": {"primary": ["backup"]}},
        limits={"max_total_model_calls": 2},
    )
    gateway = LiteLLMGateway(cfg)
    with pytest.raises(BudgetExceeded):
        gateway.call("primary", [{"role": "user", "content": "hello"}], Budget.from_config(cfg))
    assert model_server[0] == ["primary", "primary"]
    gateway.close()


def test_real_litellm_auth_failure_does_not_fallback(model_server) -> None:
    model_server[1]["primary_status"] = 401
    cfg = gateway_config(fallback={"enabled": True, "models": {"primary": ["backup"]}})
    gateway = LiteLLMGateway(cfg)
    with pytest.raises(IntegrationError):
        gateway.call("primary", [{"role": "user", "content": "hello"}], Budget.from_config(cfg))
    assert model_server[0] == ["primary"]
    gateway.close()


@pytest.mark.parametrize("cut", [False, True])
def test_real_litellm_reports_a_streamed_answer_that_is_cut_off(model_server, cut: bool) -> None:
    """LiteLLM 1.102.1 passed the first part on as a whole answer."""
    model_server[1].update(primary_status=200, cut=cut)
    gateway = LiteLLMGateway(gateway_config())
    messages = [{"role": "user", "content": "How long is the warranty?"}]
    try:
        stream = gateway._router("primary").completion(model="primary", messages=messages, stream=True)
        if cut:
            with pytest.raises(gateway.sdk.APIConnectionError, match="finish_reason"):
                list(stream)
        else:
            text = "".join(chunk.choices[0].delta.content or "" for chunk in stream)
            assert text == "The warranty is 2 years, but it excludes water damage"
        assert model_server[0] == ["primary"]  # no hidden second attempt
    finally:
        gateway.close()


def test_qdrant_dates_and_hybrid_filter(tmp_path: Path, monkeypatch) -> None:
    import qdrant_client

    client = qdrant_client.QdrantClient(location=":memory:")
    monkeypatch.setattr(qdrant_client, "QdrantClient", lambda **kwargs: client)
    monkeypatch.setenv("QDRANT_URL", "http://unused")
    cfg = Config.model_validate(
        {
            "storage": {"enabled": True, "backend": "qdrant", "connection_env": "QDRANT_URL"},
            "embeddings": {"enabled": True, "model": "embedding", "dimensions": 2},
            "models": {"embedding": {"model": "openai/test"}},
            "metadata": {"fields": {"date": {"type": "date", "operators": ["eq", "in", "gte"]}}},
        }
    )
    store = QdrantStore(cfg, "dates")
    store.initialize()
    import uuid

    chunk = Chunk(str(uuid.uuid4()), "d", "annual leave", "x", {"date": "2026-09-27"}, vector=(1.0, 0.0))
    store.replace("d", [chunk], None)
    for op, value in [("eq", "2026-09-27"), ("in", ["2026-09-27"]), ("gte", "2026-09-26")]:
        result = store.search("leave", [1.0, 0.0], Condition(field="date", op=op, value=value), "hybrid", 5)
        assert len(result) == 1 and result[0].chunk.metadata["date"] == "2026-09-27"
    assert not store.search(
        "leave", [1.0, 0.0], Condition(field="date", op="gte", value="2026-09-28"), "hybrid", 5
    )
    store.close()


@pytest.mark.parametrize(
    "strategy", ["simple-shuffle", "least-busy", "latency-based-routing", "usage-based-routing"]
)
def test_real_litellm_multi_deployment_dispatch(model_server, strategy: str) -> None:
    model_server[1]["primary_status"] = 200
    cfg = Config.model_validate(
        {
            "routing": {"enabled": True, "strategy": strategy, "cooldown_seconds": 10},
            "models": {
                "pool": {
                    "deployments": [
                        {
                            "name": "one",
                            "model": "openai/primary",
                            "api_base_env": "TEST_LLM_URL",
                            "api_key_env": "TEST_LLM_KEY",
                            "rpm": 100,
                            "tpm": 10000,
                        },
                        {
                            "name": "two",
                            "model": "openai/backup",
                            "api_base_env": "TEST_LLM_URL",
                            "api_key_env": "TEST_LLM_KEY",
                            "rpm": 100,
                            "tpm": 10000,
                        },
                    ]
                }
            },
        }
    )
    gateway = LiteLLMGateway(cfg)
    try:
        budget = Budget.from_config(cfg)
        result = gateway.call("pool", [{"role": "user", "content": "test routing"}], budget)
        assert result.text == "ok" and result.model == "pool"
        assert budget.calls == 1 and len(model_server[0]) == 1
        assert model_server[0][0] in ("primary", "backup")
    finally:
        gateway.close()


def test_real_structured_response_format_dispatch(model_server) -> None:
    gateway = LiteLLMGateway(gateway_config())
    try:
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string"}},
            "required": ["answer"],
            "additionalProperties": False,
        }
        gateway.call_structured(
            "backup", [{"role": "user", "content": "test"}], Budget.from_config(gateway.config), schema
        )
        sent = model_server[1]["requests"][0]["response_format"]
        assert sent["type"] == "json_schema" and sent["json_schema"]["schema"] == schema
    finally:
        gateway.close()


def test_qdrant_parent_expansion_real_client(tmp_path: Path, base_config: dict, monkeypatch) -> None:
    import qdrant_client

    client = qdrant_client.QdrantClient(location=":memory:")
    monkeypatch.setattr(qdrant_client, "QdrantClient", lambda **kwargs: client)
    monkeypatch.setenv("QDRANT_URL", "http://unused")
    base_config["storage"] = {"enabled": True, "backend": "qdrant", "connection_env": "QDRANT_URL"}
    base_config["parent_expansion"] = {"enabled": True, "mode": "document", "max_chunks": 20}
    cfg = Config.model_validate(base_config)
    with Rag(cfg, tmp_path, store=QdrantStore(cfg, "parents")) as rag:
        rag.initialize()
        rag.ingest_text(
            "Needle match. " + "More context " * 40 + "End section.",
            document_id="p",
            source="p",
            scope={"tenant": "A"},
        )
        rag.ingest_text("Needle private.", document_id="p", source="p", scope={"tenant": "B"})
        hits = rag.retrieve("needle", scope={"tenant": "A"})
        assert len(hits) == 1 and len(hits[0].expanded_chunk_ids) > 1
        assert hits[0].chunk.text.endswith("End section.") and "private" not in hits[0].chunk.text


@pytest.mark.parametrize(
    "address, message",
    [
        ("", "Set RAG_SEARCH_MARIADB_URL to a mysql:// address"),
        ("postgresql://u:hunter22@h/x", "must look like mysql://"),
        ("mysql://u:hunter22@h", "must look like mysql://"),
        ("hunter22", "not a valid mysql:// address"),
    ],
)
def test_mariadb_address_is_checked_without_showing_it(address: str, message: str, monkeypatch) -> None:
    from configurable_rag.adapters.mariadb import mariadb_url

    monkeypatch.setenv("RAG_SEARCH_MARIADB_URL", address)
    with pytest.raises(ConfigurationError, match=message) as caught:
        mariadb_url("RAG_SEARCH_MARIADB_URL")
    assert "hunter22" not in str(caught.value)
