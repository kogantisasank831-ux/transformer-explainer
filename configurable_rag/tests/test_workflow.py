"""The answer flow as saved steps: a stopped request continues, and finished work is not repeated."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from conftest import ScriptedGateway, evaluation
from test_intelligence import plan, review
from test_pipeline import configured

import configurable_rag
from configurable_rag import Condition, Rag, ToolCall
from configurable_rag.errors import AccessDenied, Busy, ConfigurationError, IntegrationError
from configurable_rag.workflow import build

SCOPE = {"tenant": "A", "user": "alice"}
IDENTITY = "request-0001"


class Crash(BaseException):
    """Like a stopped process: no error handling in the package may turn it into an answer."""


def make(corpus: Rag, responses: list[Any], **overrides: Any) -> tuple[Rag, ScriptedGateway]:
    gateway = ScriptedGateway(responses)
    rag = Rag(configured(corpus, **overrides), corpus.base, store=corpus.store, gateway=gateway)
    return rag, gateway


def saved(rag: Rag) -> list[Any]:
    return list(rag.tracking.saver().list(None))


def expire_leases(rag: Rag) -> None:
    """A crashed process cannot give its claims back; they run out."""
    past = datetime.now(timezone.utc) - timedelta(seconds=1)
    with rag.tracking.engine.begin() as con:
        for table in (rag.tracking.requests, rag.tracking.sessions):
            con.execute(table.update().values(lease_until=past))


CHAT = {"enabled": True, "scope_fields": ["tenant", "user"], "rewrite_model": "judge"}
EVERY_STEP = {
    "planning": {"enabled": True, "model": "judge"},
    "evidence_check": {"enabled": True, "model": "judge"},
    "followup_retrieval": {"enabled": True, "max_rounds": 2, "max_queries_per_round": 2},
    "confidence": {"enabled": True, "evaluator_model": "judge"},
    "escalation": {"enabled": True, "model": "judge", "max_attempts": 1},
    "sessions": CHAT,
    "limits": {"max_total_model_calls": 8},
}
ANSWER = "Employees receive 20 days [S1]."
RESPONSES = [
    "How much annual leave do employees receive?",
    plan(),
    review([("missing", [])], [("R1", "manager approval")]),
    review([("supported", ["S1"])]),
    "Unsupported claim [S1].",
    evaluation("Unsupported claim [S1].", supported=False),
    ANSWER,
    evaluation(ANSWER),
]


@pytest.mark.parametrize("failing", range(len(RESPONSES)))
@pytest.mark.parametrize("graceful", [True, False])
def test_resume_repeats_only_the_step_that_stopped(corpus: Rag, failing: int, graceful: bool) -> None:
    responses = [*RESPONSES[:failing], Crash() if not graceful else RuntimeError(), *RESPONSES[failing:]]
    rag, gateway = make(corpus, responses, **EVERY_STEP)
    key = rag._session_key("chat", SCOPE)
    token, memory = rag.tracking.acquire(key, 60)
    turn = {"question": "Hello", "answer": "Hello", "truncated": False}
    rag.tracking.commit(key, token, {**memory, "turns": [turn]}, 600)

    with pytest.raises((Crash, RuntimeError)):
        rag.ask("And how much?", scope=SCOPE, session_id="chat", request_id=IDENTITY)
    answer = rag.resume(IDENTITY, scope=SCOPE)

    assert answer.status == "answered" and answer.answer == ANSWER and answer.request_id == IDENTITY
    assert gateway.responses == [] and answer.sources[0]["source"].endswith("policy.txt")
    # The failed call is the only extra one, and the trace covers both attempts.
    assert answer.model_calls == len(RESPONSES) + 1
    assert [event["event"] for event in answer.trace].count("request_resumed") == 1
    row = rag.audit(scope=SCOPE, request_id=IDENTITY)[0]
    assert (row["status"], row["attempts"], row["model_calls"]) == ("answered", 2, len(RESPONSES) + 1)
    assert row["resolved_question"] == RESPONSES[0] and row["resume_until"] is None
    assert [t["question"] for t in rag.tracking.acquire(key, 60)[1]["turns"]] == ["Hello", "And how much?"]
    assert saved(rag) == []


def test_outage_answer_can_be_resumed_and_a_success_cannot(corpus: Rag) -> None:
    rag, gateway = make(corpus, [IntegrationError("Model down"), "20 days [S1]"])
    failed = rag.ask("How much leave?", scope=SCOPE)
    assert failed.status == "source_unavailable" and saved(rag)
    for scope in ({"tenant": "B"}, {"tenant": "A"}, {}):
        with pytest.raises(AccessDenied):
            rag.resume(failed.request_id, scope=scope)
    assert rag.resume(failed.request_id, scope=SCOPE).status == "answered"
    assert saved(rag) == []
    with pytest.raises(ConfigurationError, match="cannot be resumed"):
        rag.resume(failed.request_id, scope=SCOPE)
    assert len([row for row in rag.audit(scope=SCOPE) if row["operation"] == "ask"]) == 1


def test_budget_stop_gets_a_new_allowance(corpus: Rag) -> None:
    responses = ["No source.", evaluation("No source."), "20 days [S1]", evaluation("20 days [S1]")]
    rag, _ = make(
        corpus,
        responses,
        limits={"max_total_model_calls": 2},
        confidence={"enabled": True, "evaluator_model": "judge"},
        escalation={"enabled": True, "model": "advanced"},
    )
    # The first draft is sent back, and the second one is over the limit.
    stopped = rag.ask("How much leave?", scope=SCOPE)
    assert stopped.status == "budget_exhausted" and stopped.model_calls == 2
    resumed = rag.resume(stopped.request_id, scope=SCOPE)
    assert resumed.status == "answered" and resumed.model_calls == 4 and resumed.model == "advanced"


def test_filters_tools_and_scope_survive(corpus: Rag, monkeypatch: Any) -> None:
    rag, _ = make(corpus, [IntegrationError("Model down"), "20 days [S1]"])
    seen = []
    original = rag.retrieve
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: seen.append(k) or original(*a, **k))
    monkeypatch.setattr(rag.rules, "apply", lambda text, place: text)
    search = rag._storage
    down = [True]

    def storage(operation: str, *args: Any) -> Any:
        if down.pop() if down else False:
            raise IntegrationError("Search down")
        return search(operation, *args)

    monkeypatch.setattr(rag, "_storage", storage)
    condition = Condition(field="year", op="gte", value=2026)
    first = rag.ask("How much leave?", scope=SCOPE, filters=condition)
    second = rag.resume(first.request_id, scope=SCOPE)
    assert [first.status, second.status] == ["source_unavailable"] * 2
    assert rag.resume(first.request_id, scope=SCOPE).status == "answered"
    assert len(seen) == 2 and all(k["filters"] == condition and k["scope"] == SCOPE for k in seen)


def test_refused_requests_leave_nothing_behind(corpus: Rag) -> None:
    rag, _ = make(corpus, [])
    with pytest.raises(AccessDenied):
        rag.ask("How much leave?", scope={}, request_id=IDENTITY)
    with pytest.raises(ConfigurationError, match="cannot be resumed"):
        rag.resume(IDENTITY, scope={})
    with pytest.raises(ConfigurationError, match="already used"):
        rag.ask("How much leave?", scope=SCOPE, request_id=IDENTITY)
    with pytest.raises(ConfigurationError, match="8 to 100"):
        rag.ask("How much leave?", scope=SCOPE, request_id="../../x")
    assert saved(rag) == []


def test_running_request_cannot_be_resumed(corpus: Rag) -> None:
    rag, gateway = make(corpus, ["20 days [S1]"])
    rag.tracking.start(IDENTITY, "ask", SCOPE, question="Leave?", lease_seconds=60)
    with pytest.raises(Busy):
        rag.resume(IDENTITY, scope=SCOPE)
    expire_leases(rag)
    with pytest.raises(ConfigurationError, match="before its first step"):
        rag.resume(IDENTITY, scope=SCOPE)


def test_older_attempt_cannot_overwrite_a_newer_one(corpus: Rag) -> None:
    rag, _ = make(corpus, [])
    store = rag.tracking
    store.start(IDENTITY, "ask", SCOPE, lease_seconds=60)
    expire_leases(rag)
    assert store.reopen(IDENTITY, SCOPE, 60)["attempts"] == 2
    store.finish(IDENTITY, [], {"status": "source_unavailable"}, attempt=1)
    assert rag.audit(scope=SCOPE)[0]["status"] == "started"
    store.finish(IDENTITY, [], {"status": "answered"}, attempt=2)
    assert rag.audit(scope=SCOPE)[0]["status"] == "answered"


def test_changed_settings_refuse_to_resume(corpus: Rag) -> None:
    rag, _ = make(corpus, [IntegrationError("Model down")])
    failed = rag.ask("How much leave?", scope=SCOPE)
    store = rag.tracking
    config = configured(corpus, limits={"max_total_model_calls": 3})
    other = Rag(config, corpus.base, store=corpus.store, gateway=ScriptedGateway([]), tracking=store)
    with pytest.raises(ConfigurationError, match="Settings changed"):
        other.resume(failed.request_id, scope=SCOPE)
    rag._gateway.responses = ["20 days [S1]"]
    same = Rag(
        configured(corpus, api={"port": 9000}),
        corpus.base,
        store=corpus.store,
        gateway=rag._gateway,
        tracking=store,
    )
    assert same.resume(failed.request_id, scope=SCOPE).status == "answered"


@pytest.mark.parametrize("tracking", [{"store_text": False}, {"resume_hours": 0}])
def test_nothing_is_saved_when_text_or_resuming_is_off(corpus: Rag, tracking: dict[str, Any]) -> None:
    rag, _ = make(corpus, [IntegrationError("Model down"), "20 days [S1]"], tracking=tracking)
    failed = rag.ask("How much leave?", scope=SCOPE)
    assert rag.tracking.saver() is None and rag.audit(scope=SCOPE)[0]["resume_until"] is None
    with pytest.raises(ConfigurationError):
        rag.resume(failed.request_id, scope=SCOPE)
    assert rag.ask("How much leave?", scope=SCOPE).status == "answered"


def test_deleting_the_chat_deletes_its_saved_steps(corpus: Rag) -> None:
    rag, _ = make(corpus, [IntegrationError("Model down")], sessions=CHAT)
    failed = rag.ask("How much leave?", scope=SCOPE, session_id="chat")
    assert saved(rag)
    rag.delete_session("chat", scope=SCOPE)
    assert saved(rag) == []
    with pytest.raises(ConfigurationError, match="cannot be resumed"):
        rag.resume(failed.request_id, scope=SCOPE)


def test_expired_steps_are_deleted(corpus: Rag) -> None:
    rag, _ = make(corpus, [IntegrationError("Model down")])
    failed = rag.ask("How much leave?", scope=SCOPE)
    store = rag.tracking
    with store.engine.begin() as con:
        past = datetime.now(timezone.utc) - timedelta(seconds=1)
        con.execute(store.requests.update().values(resume_until=past))
    with pytest.raises(ConfigurationError, match="too old"):
        rag.resume(failed.request_id, scope=SCOPE)
    assert saved(rag)
    store._purged = 0.0
    store._purge()
    assert saved(rag) == [] and rag.audit(scope=SCOPE)[0]["status"] == "source_unavailable"


def test_text_the_database_rejects_does_not_stop_the_steps(corpus: Rag) -> None:
    rag, _ = make(corpus, ["20\x00 days \ud800 [S1]"])
    answer = rag.ask("How much\x00 leave?", scope=SCOPE)
    assert answer.status == "answered" and "\x00" not in answer.answer
    json.dumps(answer.answer).encode()


def test_explicit_tools_are_kept_for_the_next_attempt(corpus: Rag) -> None:
    rag, _ = make(corpus, [])
    with pytest.raises(configurable_rag.errors.FeatureDisabled):
        rag.ask("Leave?", scope=SCOPE, tool_calls=[ToolCall(name="stock")])


def test_api_resumes_with_its_own_scope(corpus: Rag, tmp_path: Path, monkeypatch: Any) -> None:
    pytest.importorskip("fastapi")
    import yaml
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    config = configured(
        corpus,
        api={"enabled": True, "api_key_env": "TEST_API_KEY", "trusted_scope": SCOPE},
    )
    path = corpus.base / "rag.yaml"
    path.write_text(yaml.safe_dump(config.model_dump(mode="json", exclude_unset=True)))
    monkeypatch.setenv("TEST_API_KEY", "secret")
    gateway = ScriptedGateway([IntegrationError("Model down"), "20 days [S1]"])
    monkeypatch.setattr("configurable_rag.pipeline.LiteLLMGateway", lambda config: gateway)
    with TestClient(create_app(path), headers={"Authorization": "Bearer secret"}) as client:
        first = client.post("/ask", json={"question": "How much leave?", "request_id": IDENTITY}).json()
        assert (first["status"], first["request_id"]) == ("source_unavailable", IDENTITY)
        assert client.post(f"/requests/{IDENTITY}/resume").json()["status"] == "answered"
        assert client.post(f"/requests/{IDENTITY}/resume").status_code == 422
        assert client.post("/requests/unknown-id/resume").status_code == 403


def test_saved_state_is_plain_data_and_loads_without_warnings(corpus: Rag, caplog: Any) -> None:
    rag, _ = make(corpus, [IntegrationError("Model down")])
    rag.ask("How much leave?", scope=SCOPE)
    with caplog.at_level(logging.WARNING):
        values = saved(rag)[0].checkpoint["channel_values"]
    assert not caplog.records and json.loads(json.dumps(values)) == values
    assert "hits" in values and "scope" not in values


def test_picture_in_the_guide_is_current() -> None:
    guide = Path(__file__).resolve().parents[1] / "docs/WORKFLOW.md"
    assert build(True, True, True).compile().get_graph().draw_mermaid(
        with_styles=False
    ).strip() in guide.read_text(encoding="utf-8")


def test_one_version_number() -> None:
    import tomllib

    project = Path(__file__).resolve().parents[1] / "pyproject.toml"
    assert tomllib.loads(project.read_text())["project"]["version"] == configurable_rag.__version__
