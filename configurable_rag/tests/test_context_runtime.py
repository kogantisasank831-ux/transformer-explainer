from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa
from conftest import ScriptedGateway
from pydantic import ValidationError
from test_pipeline import configured

from configurable_rag import Config, Rag
from configurable_rag.config import Tracking
from configurable_rag.errors import (
    AccessDenied,
    Busy,
    ConfigurationError,
    FeatureDisabled,
    GuardrailBlocked,
    IntegrationError,
)
from configurable_rag.freshness import select_fresh
from configurable_rag.models import Budget
from configurable_rag.summarisation import compress
from configurable_rag.types import Chunk, Hit


def build(corpus: Rag, responses: list[str], **overrides: Any) -> tuple[Rag, ScriptedGateway]:
    gateway = ScriptedGateway(responses)
    return Rag(configured(corpus, **overrides), corpus.base, store=corpus.store, gateway=gateway), gateway


def summary() -> dict[str, Any]:
    return {"enabled": True, "model": "judge", "trigger_chars": 1, "max_output_chars": 64}


def session(**extra: Any) -> dict[str, Any]:
    return {"enabled": True, "scope_fields": ["tenant", "user"], "rewrite_model": "judge", **extra}


def test_absent_features_still_record_the_request(corpus: Rag) -> None:
    rag, gateway = build(corpus, ["20 days [S1]"])
    assert rag.ask("leave", scope={"tenant": "A"}).status == "answered"
    assert gateway.aliases == ["primary"]
    assert [row["operation"] for row in rag.audit(scope={"tenant": "A"})] == ["ask", "ingest"]
    with pytest.raises(FeatureDisabled):
        rag.metrics(scope={"tenant": "A"})
    with pytest.raises(FeatureDisabled):
        rag.ask("leave", scope={"tenant": "A"}, session_id="s")


@pytest.mark.parametrize("section", ["retrieved_text_summary", "tool_result_summary", "sessions"])
def test_enabled_features_require_dependencies(section: str) -> None:
    with pytest.raises(ValidationError):
        Config.model_validate({section: {"enabled": True}})


def test_document_compression_preserves_originals(corpus: Rag) -> None:
    rag, gateway = build(
        corpus,
        [json.dumps({"passages": ["Employees receive 20 days annual leave."]}), "20 days [S1]"],
        retrieved_text_summary=summary(),
    )
    answer = rag.ask("leave", scope={"tenant": "A"})
    assert answer.status == "answered" and gateway.aliases == ["judge", "primary"]
    assert answer.sources[0]["compressed"]
    assert "manager approval" not in answer.sources[0]["text"]
    assert "manager approval" in answer.original_sources[0]["text"]
    assert answer.original_sources[0]["id"] == "S1"


@pytest.mark.parametrize(
    "response",
    [
        '{"passages":["Employees receive 99 days annual leave."]}',
        '{"passages":[]}',
        '{"passages":[""]}',
        '{"passages":["Leave requires manager approval.","Employees receive 20 days annual leave."]}',
        '{"passages":["Employees receive 20 days annual leave."],"extra":1}',
        "not JSON",
    ],
)
def test_invalid_compression_withholds_answer(corpus: Rag, response: str) -> None:
    rag, gateway = build(corpus, [response], retrieved_text_summary=summary())
    assert rag.ask("leave", scope={"tenant": "A"}).status == "source_unavailable"
    assert gateway.aliases == ["judge"]


def test_compression_cache_is_request_local(corpus: Rag) -> None:
    response = '{"passages":["20 days"]}'
    rag, gateway = build(corpus, [response, response], retrieved_text_summary=summary())
    budget = Budget.from_config(rag.config)
    text = "Employees receive 20 days annual leave. " * 3
    one = compress(rag, "leave", text, "document", budget)
    assert one == compress(rag, "leave", text, "document", budget)
    compress(rag, "leave", text, "document", Budget.from_config(rag.config))
    assert len(gateway.aliases) == 2


def test_summary_budget_shared_and_input_bounded(corpus: Rag) -> None:
    rag, gateway = build(
        corpus,
        ['{"passages":["20 days"]}'],
        retrieved_text_summary=summary(),
        limits={"max_total_model_calls": 1},
    )
    assert rag.ask("leave", scope={"tenant": "A"}).status == "budget_exhausted"
    with pytest.raises(IntegrationError):
        compress(rag, "q", "x" * 60001, "document", Budget.from_config(rag.config))
    assert gateway.aliases == ["judge"]


def tool_config() -> dict[str, Any]:
    return {
        "enabled": True,
        "sources": {"db": {"dialect": "sqlite", "connection_env": "LIVE"}},
        "tools": {"get": {"source": "db", "description": "test", "query_file": "get.sql"}},
    }


def test_tool_compression_retains_rows_and_provenance(corpus: Rag) -> None:
    rag, _ = build(
        corpus,
        ['{"row_indices":[1]}'],
        live_data=tool_config(),
        tool_result_summary={**summary(), "max_output_chars": 600},
    )
    data = {
        "tool": "get",
        "fetched_at": "2026-09-29",
        "truncated": True,
        "rows": [{"id": 1, "value": "x" * 1000}, {"id": 2, "value": 99, "unit": "tonnes"}],
    }
    budget = Budget.from_config(rag.config)
    evidence = rag._evidence([], [data], "id 2", budget)
    selected = json.loads(evidence[0]["text"])
    assert selected["rows"] == [data["rows"][1]]
    assert selected["selection_incomplete"] and selected["truncated"]
    assert selected["fetched_at"] == data["fetched_at"]
    assert json.loads(budget.originals[evidence[0]["original_ref"]]) == data


@pytest.mark.parametrize("indices", [[-1], [2], [0, 0], [1, 0], [True], []])
def test_tool_summary_rejects_bad_row_selection(corpus: Rag, indices: list[Any]) -> None:
    rag, _ = build(
        corpus,
        [json.dumps({"row_indices": indices})],
        live_data=tool_config(),
        tool_result_summary={**summary(), "max_output_chars": 600},
    )
    with pytest.raises(IntegrationError):
        compress(
            rag,
            "q",
            json.dumps({"rows": [{"a": "x" * 1000}, {"a": "b"}]}),
            "tool",
            Budget.from_config(rag.config),
        )


def test_compression_used_by_checker(corpus: Rag) -> None:
    from test_intelligence import review

    rag, _ = build(
        corpus,
        ['{"passages":["20 days"]}', review([("supported", ["S1"])]), "20 days [S1]"],
        retrieved_text_summary=summary(),
        evidence_check={"enabled": True, "model": "judge"},
    )
    assert rag.ask("leave", scope={"tenant": "A"}).status == "answered"


def test_session_persists_across_instances_and_isolates_users(corpus: Rag) -> None:
    scope = {"tenant": "A", "user": "alice"}
    rag, _ = build(corpus, ["20 days [S1]"], sessions=session())
    assert rag.ask("annual leave", scope=scope, session_id="chat").status == "answered"
    other, gateway = build(
        corpus, ["annual leave approval", "Manager approval [S1]", "20 days [S1]"], sessions=session()
    )
    assert other.ask("Who approves it?", scope=scope, session_id="chat").status == "answered"
    assert gateway.aliases == ["judge", "primary"]
    assert other.ask("leave", scope={"tenant": "A", "user": "bob"}, session_id="chat").status == "answered"
    assert gateway.aliases[-1] == "primary"


def test_session_requires_scope_before_model(corpus: Rag) -> None:
    rag, gateway = build(corpus, [], sessions=session())
    with pytest.raises(AccessDenied):
        rag.ask("leave", scope={"tenant": "A"}, session_id="chat")
    assert not gateway.aliases


def test_session_summary_rolling_and_delete(corpus: Rag) -> None:
    rag, gateway = build(
        corpus,
        [
            "20 days [S1]",
            "annual leave approval",
            "Manager approval [S1]",
            '{"summary":"User asked about annual leave. Prior answer unverified."}',
            "20 days [S1]",
        ],
        sessions=session(recent_turns=1, summarisation={"enabled": True, "model": "judge"}),
    )
    scope = {"tenant": "A", "user": "alice"}
    rag.ask("annual leave", scope=scope, session_id="chat")
    answer = rag.ask("who approves?", scope=scope, session_id="chat")
    assert answer.status == "answered"
    assert any(t["event"] == "session_summarised" for t in answer.trace)
    key = rag._session_key("chat", scope)
    store = rag.tracking
    token, state = store.acquire(key, 10)
    assert len(state["turns"]) == 1 and "unverified" in state["summary"]
    store.release(key, token)
    rag.delete_session("chat", scope=scope)
    rag.ask("leave", scope=scope, session_id="chat")
    assert gateway.aliases[-1] == "primary"


def test_sessions_disabled_summary_uses_recent_window(corpus: Rag) -> None:
    rag, gateway = build(
        corpus, ["20 days [S1]", "annual leave", "20 days [S1]"], sessions=session(recent_turns=1)
    )
    scope = {"tenant": "A", "user": "alice"}
    rag.ask("leave", scope=scope, session_id="chat")
    answer = rag.ask("and again?", scope=scope, session_id="chat")
    assert any(t["event"] == "session_history_trimmed" for t in answer.trace)
    assert gateway.aliases == ["primary", "judge", "primary"]


def test_session_expiry_and_busy(tmp_path: Path, monkeypatch) -> None:
    import configurable_rag.tracking as module

    monkeypatch.setattr(module.time, "time", lambda: 100.0)
    store = module.TrackingStore(sa.create_engine(f"sqlite:///{tmp_path / 'state.db'}"), Tracking())
    token, _ = store.acquire("s", 10)
    with pytest.raises(Busy):
        store.acquire("s", 10)
    with pytest.raises(Busy):
        store.delete_session("s")
    store.commit("s", token, {"turns": [1]}, 2)
    monkeypatch.setattr(module.time, "time", lambda: 103.0)
    token2, state = store.acquire("s", 10)
    assert state["turns"] == []
    with pytest.raises(Busy):
        store.commit("s", token, {}, 2)
    store.release("s", token2)


def test_failed_session_turn_does_not_enter_history(corpus: Rag) -> None:
    rag, _ = build(corpus, [IntegrationError("down")], sessions=session())
    scope = {"tenant": "A", "user": "alice"}
    assert rag.ask("leave", scope=scope, session_id="s").status == "source_unavailable"
    store = rag.tracking
    token, state = store.acquire(rag._session_key("s", scope), 10)
    assert state["turns"] == []
    store.release(rag._session_key("s", scope), token)


def test_monitoring_and_reviewed_feedback(corpus: Rag, tmp_path: Path) -> None:
    rag, _ = build(corpus, ["20 days [S1]"], monitoring={"enabled": True}, feedback={"enabled": True})
    scope = {"tenant": "A"}
    answer = rag.ask("annual leave", scope=scope)
    metrics = rag.metrics(scope=scope)
    assert metrics["requests"] == 1 and metrics["model_calls"] == 1
    assert rag.metrics(scope={"tenant": "B"})["requests"] == 0
    data = {
        "request_id": answer.request_id,
        "rating": "helpful",
        "reference": "20 days",
        "expected_sources": ["policy.txt"],
    }
    with pytest.raises(AccessDenied):
        rag.submit_feedback(data, scope={"tenant": "B"})
    identity = rag.submit_feedback(data, scope=scope)
    assert rag.export_feedback(tmp_path / "unreviewed.jsonl", scope=scope) == 0
    rag.approve_feedback(identity, scope=scope)
    assert rag.export_feedback(tmp_path / "reviewed.jsonl", scope=scope) == 1
    case = json.loads((tmp_path / "reviewed.jsonl").read_text())
    assert case == {"question": "annual leave", "reference": "20 days", "expected_sources": ["policy.txt"]}
    rag.submit_feedback({**data, "reference": "changed"}, scope=scope)
    assert rag.export_feedback(tmp_path / "revoked.jsonl", scope=scope) == 0


def test_monitoring_error_and_abstention(corpus: Rag) -> None:
    rag, _ = build(corpus, [], monitoring={"enabled": True})
    assert rag.ask("zzzznomatch", scope={"tenant": "A"}).status == "insufficient_evidence"
    metrics = rag.metrics(scope={"tenant": "A"})
    assert metrics["retrieval_failures"] == 1 and metrics["abstentions"] == 1


def freshness_hit(identity: str, age: int, authority: str = "official") -> Hit:
    timestamp = (datetime.now(timezone.utc) - timedelta(days=age)).isoformat()
    return Hit(
        Chunk(
            identity,
            identity,
            "policy",
            identity,
            {"updated": timestamp, "policy": "leave", "authority": authority},
        ),
        1,
        "keyword",
    )


def fresh_config(corpus: Rag, **extra: Any) -> Any:
    metadata = corpus.config.metadata.model_dump()
    metadata["fields"].update({key: {"type": "string"} for key in ("updated", "policy", "authority")})
    return configured(
        corpus,
        metadata=metadata,
        freshness={
            "enabled": True,
            "timestamp_field": "updated",
            "document_key_field": "policy",
            "authority_field": "authority",
            "authority_order": ["official", "draft"],
            **extra,
        },
    ).freshness


def test_freshness_authority_date_and_scope_candidates(corpus: Rag) -> None:
    hits = [freshness_hit("draft", 0, "draft"), freshness_hit("old", 5), freshness_hit("current", 1)]
    selected = select_fresh(hits, fresh_config(corpus, max_age_days=3))
    assert [h.chunk.id for h in selected] == ["current"]
    assert not select_fresh([freshness_hit("future", -1)], fresh_config(corpus))
    bad = replace(hits[0], chunk=replace(hits[0].chunk, metadata={}))
    assert select_fresh([bad], fresh_config(corpus)) == []
    with pytest.raises(IntegrationError):
        select_fresh([bad], fresh_config(corpus, missing="error"))


@pytest.mark.asyncio
async def test_worker_pool_reuses_clients_and_rejects_overload(corpus: Rag) -> None:
    from configurable_rag.runtime import Runtime

    cfg = configured(
        corpus,
        api={"enabled": True, "api_key_env": "KEY", "concurrency": {"enabled": True, "max_requests": 1}},
    )
    runtime = Runtime(cfg, corpus.base)
    entered, release = threading.Event(), threading.Event()

    def blocking(rag: Rag) -> int:
        entered.set()
        assert release.wait(5)
        return id(rag)

    try:
        task = asyncio.create_task(runtime.run(blocking))
        assert await asyncio.to_thread(entered.wait, 5)
        with pytest.raises(Busy):
            await runtime.run(lambda rag: None)
        release.set()
        identity = await task
        assert await runtime.run(id) == identity
        assert len(runtime.clients) == 1
    finally:
        release.set()
        await asyncio.to_thread(runtime.close)


@pytest.mark.asyncio
async def test_cancelled_waiter_does_not_release_running_worker(corpus: Rag) -> None:
    from configurable_rag.runtime import Runtime

    cfg = configured(
        corpus,
        api={"enabled": True, "api_key_env": "KEY", "concurrency": {"enabled": True, "max_requests": 1}},
    )
    runtime = Runtime(cfg, corpus.base)
    entered, release = threading.Event(), threading.Event()

    def work(rag: Rag) -> None:
        entered.set()
        release.wait(5)

    try:
        task = asyncio.create_task(runtime.run(work))
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(Busy):
            await runtime.run(lambda rag: None)
    finally:
        release.set()
        await asyncio.to_thread(runtime.close)


def test_api_pool_and_optional_routes(corpus: Rag, tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    cfg = configured(
        corpus,
        api={
            "enabled": True,
            "api_key_env": "KEY",
            "trusted_scope": {"tenant": "A", "user": "alice"},
            "concurrency": {"enabled": True, "max_requests": 1},
        },
        monitoring={"enabled": True},
        feedback={"enabled": True},
        sessions=session(),
    )
    path = tmp_path / "api.yaml"
    path.write_text(json.dumps(cfg.model_dump()))
    monkeypatch.setenv("KEY", "test")
    with TestClient(create_app(path)) as client:
        headers = {"Authorization": "Bearer test"}
        assert client.get("/metrics").status_code in (401, 403)
        assert client.get("/metrics", headers=headers).json()["requests"] == 0
        assert client.post("/retrieve", headers=headers, json={"question": "leave"}).status_code == 200
        assert client.delete("/sessions/chat", headers=headers).status_code == 200
        assert (
            client.post(
                "/feedback", headers=headers, json={"request_id": "fake", "rating": "helpful"}
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/feedback",
                headers=headers,
                json={"request_id": "fake", "rating": "helpful", "approved": True},
            ).status_code
            == 422
        )


def test_evaluation_gates_and_negative_cases(corpus: Rag, tmp_path: Path) -> None:
    rag, _ = build(
        corpus,
        ["20 days [S1]"],
        evaluation={
            "enabled": True,
            "metrics": ["answer_exact_match"],
            "minimum_scores": {"answer_exact_match": 1.0},
            "max_unanswered_rate": 0.0,
        },
    )
    dataset = tmp_path / "gold.jsonl"
    dataset.write_text(
        json.dumps({"question": "leave", "reference": "20 days", "expected_status": "answered"})
        + "\n"
        + json.dumps({"question": "zzznomatch", "expected_status": "insufficient_evidence"})
        + "\n"
    )
    report = rag.evaluate(dataset, scope={"tenant": "A"})
    assert report["means"]["answer_exact_match"] == 1.0
    assert report["results"][1]["status_match"] is True
    assert report["failed_gates"] == ["max_unanswered_rate"]


def test_summary_failure_does_not_commit_answer_to_session(corpus: Rag) -> None:
    rag, _ = build(
        corpus,
        ["20 days [S1]", "annual leave", "20 days [S1]", '{"summary":""}'],
        sessions=session(recent_turns=1, summarisation={"enabled": True, "model": "judge"}),
    )
    scope = {"tenant": "A", "user": "alice"}
    rag.ask("leave", scope=scope, session_id="s")
    answer = rag.ask("again?", scope=scope, session_id="s")
    assert answer.status == "source_unavailable"
    store = rag.tracking
    token, state = store.acquire(rag._session_key("s", scope), 10)
    assert len(state["turns"]) == 1 and state["turns"][0]["question"] == "leave"
    store.release(rag._session_key("s", scope), token)


def test_session_summary_shares_generation_budget(corpus: Rag) -> None:
    rag, _ = build(
        corpus,
        ["20 days [S1]", "annual leave", "20 days [S1]"],
        sessions=session(recent_turns=1, summarisation={"enabled": True, "model": "judge"}),
        limits={"max_total_model_calls": 2},
    )
    scope = {"tenant": "A", "user": "alice"}
    rag.ask("leave", scope=scope, session_id="s")
    assert rag.ask("again?", scope=scope, session_id="s").status == "budget_exhausted"


def test_monitoring_counts_provider_usage_and_survives_restart(corpus: Rag) -> None:
    rag, gateway = build(corpus, ["20 days [S1]"], monitoring={"enabled": True})
    original_call = gateway.call

    def measured(alias: str, messages: Any, budget: Budget) -> Any:
        budget.trace.append(
            {"event": "model_success", "usage": {"prompt_tokens": 123, "completion_tokens": 12}}
        )
        return original_call(alias, messages, budget)

    gateway.call = measured
    rag.ask("leave", scope={"tenant": "A"})
    restarted, _ = build(corpus, [], monitoring={"enabled": True})
    metrics = restarted.metrics(scope={"tenant": "A"})
    assert metrics["prompt_tokens"] == 123 and metrics["completion_tokens"] == 12


def test_feedback_retention_and_overwrite_protection(corpus: Rag, tmp_path: Path) -> None:
    rag, _ = build(corpus, ["20 days [S1]"], feedback={"enabled": True})
    answer = rag.ask("leave", scope={"tenant": "A"})
    with sqlite3.connect(tmp_path / "tracking.db") as con:
        con.execute("UPDATE rag_requests SET created_at='2020-01-01 00:00:00.000000'")
    with pytest.raises(AccessDenied):
        rag.submit_feedback({"request_id": answer.request_id, "rating": "helpful"}, scope={"tenant": "A"})
    target = tmp_path / "existing.jsonl"
    target.write_text("preserve")
    with pytest.raises(FileExistsError):
        rag.export_feedback(target, scope={"tenant": "A"})
    assert target.read_text() == "preserve"


def test_freshness_applied_before_top_k(corpus: Rag) -> None:
    cfg = fresh_config(corpus, max_age_days=2)
    metadata = corpus.config.metadata.model_dump()
    metadata["fields"].update({key: {"type": "string"} for key in ("updated", "policy", "authority")})
    rag, _ = build(corpus, [], metadata=metadata, freshness=cfg.model_dump())
    corpus.store.search = lambda *args: [
        replace(h, chunk=replace(h.chunk, metadata={**h.chunk.metadata, "tenant": "A"}))
        for h in [freshness_hit("old", 5), freshness_hit("current", 1)]
    ]
    hits = rag.retrieve("policy", scope={"tenant": "A"})
    assert [h.chunk.id for h in hits] == ["current"]


def test_serialized_context_bound(corpus: Rag) -> None:
    rag, _ = build(corpus, [], generation={"enabled": True, "model": "primary", "context_max_chars": 700})
    hit = freshness_hit("huge", 0)
    hit = replace(hit, chunk=replace(hit.chunk, text='"\\' * 1000))
    evidence = rag._evidence([hit], [])
    assert sum(len(json.dumps(e, default=str)) for e in evidence) <= 700
    assert evidence[0]["truncated"]


@pytest.mark.parametrize(
    ("section", "key"),
    [
        ("sessions", "path"),
        ("monitoring", "retention_days"),
        ("feedback", "path"),
        ("db_ingestion", "state_path"),
    ],
)
def test_retired_storage_settings_name_the_replacement(section: str, key: str) -> None:
    with pytest.raises(ValidationError, match=f"{section}.{key} was removed.*PostgreSQL"):
        Config.model_validate({section: {key: 1}})


@pytest.mark.asyncio
async def test_parallel_workers_are_distinct_and_closed(corpus: Rag) -> None:
    from configurable_rag.runtime import Runtime

    cfg = configured(
        corpus,
        api={"enabled": True, "api_key_env": "KEY", "concurrency": {"enabled": True, "max_requests": 2}},
    )
    runtime = Runtime(cfg, corpus.base)
    barrier = threading.Barrier(2)
    closed: list[int] = []

    def work(rag: Rag) -> int:
        rag.close = lambda: closed.append(id(rag))
        barrier.wait(timeout=5)
        return id(rag)

    try:
        identities = await asyncio.gather(runtime.run(work), runtime.run(work))
        assert len(set(identities)) == 2
    finally:
        await asyncio.to_thread(runtime.close)
    assert set(closed) == set(identities)


def test_api_overload_returns_retry_after(corpus: Rag, tmp_path: Path, monkeypatch) -> None:
    from concurrent.futures import ThreadPoolExecutor

    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    cfg = configured(
        corpus,
        api={
            "enabled": True,
            "api_key_env": "KEY",
            "trusted_scope": {"tenant": "A"},
            "concurrency": {"enabled": True, "max_requests": 1},
        },
    )
    path = tmp_path / "api.yaml"
    path.write_text(json.dumps(cfg.model_dump()))
    monkeypatch.setenv("KEY", "test")
    entered, release = threading.Event(), threading.Event()

    def blocked(self: Rag, *args: Any, **kwargs: Any) -> list[Any]:
        entered.set()
        assert release.wait(5)
        return []

    monkeypatch.setattr(Rag, "retrieve", blocked)
    headers = {"Authorization": "Bearer test"}
    with TestClient(create_app(path)) as client, ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(client.post, "/retrieve", headers=headers, json={"question": "leave"})
        try:
            assert entered.wait(5)
            busy = client.post("/retrieve", headers=headers, json={"question": "leave"})
            assert busy.status_code == 429 and busy.headers["Retry-After"] == "1"
        finally:
            release.set()
        assert first.result(timeout=5).status_code == 200


def test_postgresql_is_required(corpus: Rag, monkeypatch: Any) -> None:
    from configurable_rag.tracking import create_tracking

    monkeypatch.setattr("configurable_rag.pipeline.create_tracking", create_tracking)
    monkeypatch.delenv("RAG_POSTGRES_URL", raising=False)
    rag, gateway = build(corpus, ["20 days [S1]"])
    with pytest.raises(ConfigurationError, match="Set RAG_POSTGRES_URL"):
        rag.ask("leave", scope={"tenant": "A"})
    monkeypatch.setenv("RAG_POSTGRES_URL", "mysql://u:secret@host/db")
    with pytest.raises(ConfigurationError, match="postgresql://") as caught:
        rag.ask("leave", scope={"tenant": "A"})
    assert not gateway.aliases and "secret" not in str(caught.value)


def test_text_can_be_left_out_of_the_record(corpus: Rag) -> None:
    rag, _ = build(corpus, ["20 days [S1]"], tracking={"store_text": False})
    rag.ask("a private question about leave", scope={"tenant": "A"})
    row = rag.audit(scope={"tenant": "A"})[0]
    assert row["status"] == "answered" and row["sources"] and row["model_calls"] == 1
    assert "private" not in json.dumps(row) and "20 days" not in json.dumps(row)


def test_refused_question_is_recorded_without_its_text(corpus: Rag) -> None:
    rag, _ = build(corpus, [], guardrails={"enabled": True, "blocked_patterns": ["passw0rd"]})
    with pytest.raises(GuardrailBlocked):
        rag.ask("my passw0rd", scope={"tenant": "A"})
    row = rag.audit(scope={"tenant": "A"})[0]
    assert row["status"] == "GuardrailBlocked" and "passw0rd" not in json.dumps(row)


def test_failure_to_complete_the_record_keeps_the_answer(corpus: Rag, monkeypatch: Any) -> None:
    rag, _ = build(corpus, ["20 days [S1]"])
    monkeypatch.setattr(rag.tracking, "finish", lambda *args: (_ for _ in ()).throw(IntegrationError("down")))
    assert rag.ask("leave", scope={"tenant": "A"}).status == "answered"
    assert rag.audit(scope={"tenant": "A"})[0]["status"] == "started"
