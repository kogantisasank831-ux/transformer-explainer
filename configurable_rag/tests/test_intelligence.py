from __future__ import annotations

import json
import sqlite3
from typing import Any

import pytest
from conftest import ScriptedGateway
from pydantic import ValidationError
from test_pipeline import configured

from configurable_rag import Condition, Config, Rag, ToolCall
from configurable_rag.errors import AccessDenied, GuardrailBlocked


def plan(
    requirements: list[str] | None = None,
    queries: list[str] | None = None,
    tools: list[dict[str, Any]] | None = None,
    clarification: str | None = None,
) -> str:
    return json.dumps(
        {
            "requirements": requirements or ["Leave allowance"],
            "queries": queries if queries is not None else ["annual leave"],
            "tools": tools or [],
            "clarification_question": clarification,
        }
    )


def review(
    statuses: list[tuple[str, list[str]]],
    followups: list[tuple[str, str]] | None = None,
    clarification: str | None = None,
    omitted: list[str] | None = None,
) -> str:
    return json.dumps(
        {
            "coverage": [
                {
                    "requirement_id": f"R{i + 1}",
                    "status": status,
                    "source_ids": ids,
                    "reason": "Test evidence assessment",
                }
                for i, (status, ids) in enumerate(statuses)
            ],
            "followup_queries": [{"requirement_id": req, "query": query} for req, query in (followups or [])],
            "clarification_question": clarification,
            "uncovered_question_parts": omitted or [],
        }
    )


def intelligent(corpus: Rag, responses: list[str], **overrides: Any) -> tuple[Rag, ScriptedGateway]:
    data = {
        "planning": {"enabled": True, "model": "judge"},
        "evidence_check": {"enabled": True, "model": "judge"},
        "followup_retrieval": {"enabled": True, "max_rounds": 2, "max_queries_per_round": 2},
    }
    data.update(overrides)
    gateway = ScriptedGateway(responses)
    return Rag(configured(corpus, **data), corpus.base, store=corpus.store, gateway=gateway), gateway


def test_plan_review_then_generate(corpus: Rag) -> None:
    rag, gateway = intelligent(corpus, [plan(), review([("supported", ["S1"])]), "20 days [S1]"])
    result = rag.ask("annual leave", scope={"tenant": "A"})
    assert result.status == "answered" and result.model_calls == 3
    assert gateway.aliases == ["judge", "judge", "primary"]
    assert any(e["event"] == "question_plan" for e in result.trace)


def test_planner_clarifies_before_retrieval(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> None:
    rag, gateway = intelligent(corpus, [plan(queries=[], clarification="Which plant and date should I use?")])
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: pytest.fail("Retrieval must not run"))
    result = rag.ask("What was production?", scope={"tenant": "A"})
    assert result.status == "needs_clarification" and result.answer == "Which plant and date should I use?"
    assert gateway.aliases == ["judge"]


def test_checker_can_request_clarification(corpus: Rag) -> None:
    rag, _ = intelligent(corpus, [plan(), review([("missing", [])], clarification="Which year applies?")])
    assert rag.ask("annual leave", scope={"tenant": "A"}).status == "needs_clarification"


def test_missing_evidence_gets_targeted_search_with_same_scope_and_filters(
    corpus: Rag, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus.ingest_text(
        "Parental benefit duration: 15 weeks.",
        document_id="parental",
        source="parental.txt",
        metadata={"year": 2026},
        scope={"tenant": "A"},
    )
    corpus.ingest_text(
        "Parental benefit duration: 99 weeks.",
        document_id="parental",
        source="parental.txt",
        metadata={"year": 2026},
        scope={"tenant": "B"},
    )
    rag, gateway = intelligent(
        corpus,
        [
            plan(["Annual leave", "Parental benefit"]),
            review([("supported", ["S1"]), ("missing", [])], [("R2", "parental benefit")]),
            review([("supported", ["S2"]), ("supported", ["S1"])]),
            "20 days [S2]; 15 weeks [S1]",
        ],
    )
    observed = []
    original = rag.retrieve

    def capture(question: str, **kwargs: Any):
        observed.append((question, kwargs["scope"], kwargs["filters"]))
        return original(question, **kwargs)

    monkeypatch.setattr(rag, "retrieve", capture)
    condition = Condition(field="year", op="gte", value=2026)
    result = rag.ask("Annual leave and parental benefit?", scope={"tenant": "A"}, filters=condition)
    assert result.status == "answered" and gateway.aliases == ["judge", "judge", "judge", "primary"]
    assert [q for q, _, _ in observed] == ["annual leave", "parental benefit"]
    assert all(scope == {"tenant": "A"} and filters == condition for _, scope, filters in observed)
    assert all(source["metadata"]["tenant"] == "A" for source in result.sources)
    assert "99 weeks" not in json.dumps(result.sources)


def test_no_evidence_initially_can_recover(corpus: Rag) -> None:
    rag, _ = intelligent(
        corpus,
        [
            plan(queries=["unfindableterm"]),
            review([("missing", [])], [("R1", "annual leave")]),
            review([("supported", ["S1"])]),
            "20 days [S1]",
        ],
    )
    assert rag.ask("leave", scope={"tenant": "A"}).status == "answered"


def test_followup_round_limit_prevents_generation(corpus: Rag) -> None:
    rag, gateway = intelligent(
        corpus,
        [
            plan(),
            review([("missing", [])], [("R1", "missing detail one")]),
            review([("missing", [])], [("R1", "missing detail two")]),
            review([("missing", [])], [("R1", "missing detail three")]),
        ],
    )
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "insufficient_evidence" and "primary" not in gateway.aliases
    assert [e["round"] for e in result.trace if e["event"] == "planned_search"] == [0, 1, 2]


def test_duplicate_followup_stops_loop(corpus: Rag) -> None:
    rag, gateway = intelligent(corpus, [plan(), review([("missing", [])], [("R1", " ANNUAL   LEAVE ")])])
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "insufficient_evidence" and len(gateway.aliases) == 2
    assert any(e.get("reason") == "no_new_queries" for e in result.trace)


def test_conflicting_evidence_is_withheld(corpus: Rag) -> None:
    corpus.ingest_text(
        "Annual leave allowance is 30 days.",
        document_id="conflict",
        source="other.txt",
        scope={"tenant": "A"},
    )
    rag, _ = intelligent(corpus, [plan(), review([("conflict", ["S1", "S2"])])])
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "insufficient_evidence" and len(result.sources) == 2


@pytest.mark.parametrize(
    "decision",
    [
        "not json",
        review([("supported", ["S999"])]),
        review([("supported", [])]),
        review([("conflict", ["S1"])]),
        review([("supported", ["S1"]), ("supported", ["S1"])]),
        review([("supported", ["S1"])], [("R1", "already resolved")]),
        review([("missing", [])], [("R99", "unknown requirement")]),
    ],
)
def test_invalid_evidence_review_never_generates(corpus: Rag, decision: str) -> None:
    rag, gateway = intelligent(corpus, [plan(), decision])
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "not_assessed" and gateway.aliases == ["judge", "judge"]


@pytest.mark.parametrize(
    "decision",
    [
        "not json",
        plan(requirements=["duplicate", "duplicate"]),
        plan(queries=["one", "two", "three", "four"]),
        plan(tools=[{"name": "unapproved", "parameters": {}}]),
        plan(clarification="Which date?"),
        json.dumps({"requirements": ["leave"], "queries": ["leave"], "scope": {"tenant": "B"}}),
    ],
)
def test_invalid_plan_has_no_retrieval_side_effects(
    corpus: Rag, decision: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    rag, gateway = intelligent(corpus, [decision])
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: pytest.fail("Invalid plan executed"))
    assert rag.ask("leave", scope={"tenant": "A"}).status == "invalid_plan"
    assert len(gateway.aliases) == 1


def test_omitted_question_part_blocks_answer(corpus: Rag) -> None:
    rag, _ = intelligent(
        corpus, [plan(), review([("supported", ["S1"])], omitted=["Missing parental policy"])]
    )
    assert rag.ask("Annual and parental leave?", scope={"tenant": "A"}).status == "insufficient_evidence"


def test_budget_shared_by_planner_and_checker(corpus: Rag) -> None:
    rag, gateway = intelligent(
        corpus, [plan(), review([("supported", ["S1"])])], limits={"max_total_model_calls": 2}
    )
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "budget_exhausted" and result.model_calls == 2
    assert gateway.aliases == ["judge", "judge"]


def test_missing_scope_blocks_planner(corpus: Rag) -> None:
    rag, gateway = intelligent(corpus, [])
    with pytest.raises(AccessDenied):
        rag.ask("leave")
    assert not gateway.aliases


def test_clarification_passes_output_guard(corpus: Rag) -> None:
    rag, _ = intelligent(
        corpus,
        [plan(queries=[], clarification="forbidden phrase")],
        guardrails={"enabled": True, "blocked_patterns": ["forbidden"]},
    )
    with pytest.raises(GuardrailBlocked):
        rag.ask("leave", scope={"tenant": "A"})


def test_checker_without_planner_and_followup_disabled(corpus: Rag) -> None:
    rag, gateway = intelligent(
        corpus,
        [review([("supported", ["S1"])]), "20 days [S1]"],
        planning={"enabled": False},
        followup_retrieval={"enabled": False},
    )
    assert rag.ask("annual leave", scope={"tenant": "A"}).status == "answered"
    assert gateway.aliases == ["judge", "primary"]


def test_planning_without_checker(corpus: Rag) -> None:
    rag, gateway = intelligent(
        corpus,
        [plan(), "20 days [S1]"],
        evidence_check={"enabled": False},
        followup_retrieval={"enabled": False},
    )
    assert rag.ask("leave", scope={"tenant": "A"}).status == "answered"
    assert gateway.aliases == ["judge", "primary"]


def test_new_features_disabled_make_no_extra_calls(corpus: Rag) -> None:
    rag, gateway = intelligent(
        corpus,
        ["20 days [S1]"],
        planning={"enabled": False},
        evidence_check={"enabled": False},
        followup_retrieval={"enabled": False},
    )
    assert rag.ask("annual leave", scope={"tenant": "A"}).status == "answered"
    assert gateway.aliases == ["primary"]


@pytest.mark.parametrize("feature", ["planning", "evidence_check", "followup_retrieval"])
def test_new_features_validate_dependencies(feature: str) -> None:
    with pytest.raises(ValidationError):
        Config.model_validate({feature: {"enabled": True}})


def sql_profile(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    path = corpus.base / "live-intelligence.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE production (tenant TEXT, plant INTEGER, value INTEGER)")
        db.executemany("INSERT INTO production VALUES (?,?,?)", [("A", 4, 17), ("B", 4, 99)])
    monkeypatch.setenv("INTELLIGENCE_DB", "sqlite:///" + str(path))
    (corpus.base / "intelligence.sql").write_text(
        "SELECT value FROM production WHERE tenant=:tenant AND plant=:plant"
    )
    return {
        "enabled": True,
        "sources": {"ops": {"dialect": "sqlite", "connection_env": "INTELLIGENCE_DB"}},
        "tools": {
            "production": {
                "source": "ops",
                "description": "plant production",
                "query_file": "intelligence.sql",
                "parameters": {"tenant": {"source": "scope", "type": "string"}, "plant": {"type": "integer"}},
            }
        },
    }


def test_planned_live_sql_uses_trusted_scope(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> None:
    live = sql_profile(corpus, monkeypatch)
    call = {"name": "production", "parameters": {"plant": 4}}
    rag, gateway = intelligent(
        corpus,
        [
            plan(["Plant production"], queries=[], tools=[call, call]),
            review([("supported", ["S1"])]),
            "Production is 17 [S1]",
        ],
        live_data=live,
    )
    try:
        result = rag.ask("Production for plant 4?", scope={"tenant": "A"})
        assert result.status == "answered" and '"value": 99' not in result.sources[0]["text"]
        assert sum(e["event"] == "planned_tool" for e in result.trace) == 1
    finally:
        if rag._live:
            rag._live.close()


@pytest.mark.parametrize("params", [{"plant": 4, "tenant": "B"}, {"plant": "4"}, {}])
def test_invalid_planned_sql_arguments_never_execute(
    corpus: Rag, monkeypatch: pytest.MonkeyPatch, params: dict
) -> None:
    live = sql_profile(corpus, monkeypatch)
    rag, _ = intelligent(
        corpus, [plan(queries=[], tools=[{"name": "production", "parameters": params}])], live_data=live
    )
    assert rag.ask("Production?", scope={"tenant": "A"}).status == "invalid_plan"
    assert rag._live is None


def test_explicit_tools_cannot_be_overridden(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> None:
    live = sql_profile(corpus, monkeypatch)
    rag, _ = intelligent(
        corpus, [plan(queries=[], tools=[{"name": "production", "parameters": {"plant": 4}}])], live_data=live
    )
    assert rag.ask("Production?", scope={"tenant": "A"}, tool_calls=[]).status == "invalid_plan"
    assert rag._live is None


def test_explicit_tool_plan_only_selects_documents(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> None:
    live = sql_profile(corpus, monkeypatch)
    rag, _ = intelligent(
        corpus, [plan(["Production"], queries=[]), review([("supported", ["S1"])]), "17 [S1]"], live_data=live
    )
    try:
        result = rag.ask(
            "Plant 4 production?",
            scope={"tenant": "A"},
            tool_calls=[ToolCall(name="production", parameters={"plant": 4})],
        )
        assert result.status == "answered"
    finally:
        if rag._live:
            rag._live.close()


def test_no_followups_when_disabled(corpus: Rag) -> None:
    rag, gateway = intelligent(
        corpus, [plan(), review([("missing", [])])], followup_retrieval={"enabled": False}
    )
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "insufficient_evidence" and gateway.aliases == ["judge", "judge"]
    assert sum(event["event"] == "planned_search" for event in result.trace) == 1


def test_evidence_check_then_existing_quality_escalation(corpus: Rag) -> None:
    from conftest import evaluation

    wrong, right = "99 days [S1]", "20 days [S1]"
    rag, gateway = intelligent(
        corpus,
        [plan(), review([("supported", ["S1"])]), wrong, evaluation(wrong, False), right, evaluation(right)],
        confidence={"enabled": True, "evaluator_model": "judge"},
        escalation={"enabled": True, "model": "advanced"},
    )
    result = rag.ask("leave", scope={"tenant": "A"})
    assert result.status == "answered" and result.model == "advanced" and result.model_calls == 6
    assert gateway.aliases == ["judge", "judge", "primary", "judge", "advanced", "judge"]


def test_all_tools_validated_before_first_call(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> None:
    live = sql_profile(corpus, monkeypatch)
    rag, _ = intelligent(
        corpus,
        [
            plan(
                queries=[],
                tools=[
                    {"name": "production", "parameters": {"plant": 4}},
                    {"name": "production", "parameters": {"plant": "invalid"}},
                ],
            )
        ],
        live_data=live,
    )
    assert rag.ask("Production?", scope={"tenant": "A"}).status == "invalid_plan"
    assert rag._live is None


def test_api_uses_intelligent_path(corpus: Rag, monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    import configurable_rag.pipeline as pipeline
    from configurable_rag.api import create_app

    rag, gateway = intelligent(corpus, [plan(), review([("supported", ["S1"])]), "20 days [S1]"])
    monkeypatch.setattr(pipeline, "LiteLLMGateway", lambda cfg: gateway)
    monkeypatch.setenv("INTELLIGENCE_API_KEY", "test-only")
    data = rag.config.model_dump()
    data["api"] = {"enabled": True, "api_key_env": "INTELLIGENCE_API_KEY", "trusted_scope": {"tenant": "A"}}
    profile = corpus.base / "intelligent-api.yaml"
    profile.write_text(json.dumps(data))
    with TestClient(create_app(profile)) as client:
        response = client.post(
            "/ask", json={"question": "annual leave"}, headers={"Authorization": "Bearer test-only"}
        )
    assert response.status_code == 200 and response.json()["status"] == "answered"
    assert response.json()["model_calls"] == 3


def test_short_deployment_query_limit_rejects_plan(corpus: Rag) -> None:
    rag, _ = intelligent(corpus, [plan(queries=["x" * 30])], limits={"max_question_chars": 20})
    assert rag.ask("leave", scope={"tenant": "A"}).status == "invalid_plan"


def test_planning_cannot_coexist_with_legacy_auto_router(
    corpus: Rag, monkeypatch: pytest.MonkeyPatch
) -> None:
    live = sql_profile(corpus, monkeypatch)
    live.update(auto_route=True, router_model="judge")
    with pytest.raises(ValidationError):
        intelligent(corpus, [], live_data=live)
