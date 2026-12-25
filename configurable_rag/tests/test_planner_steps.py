"""Step by step: the planner reads what one lookup found before it writes the next."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError
from test_intelligence import plan
from test_question_routing import ALICE, LOOKUP, kinds, make, route  # noqa: F401
from test_settings import FILLED, clean_environment, folder  # noqa: F401

from configurable_rag import ToolCall
from configurable_rag.config import load_config
from configurable_rag.errors import GuardrailBlocked, IntegrationError

STEPS = {"enabled": True, "model": "planner", "step_by_step": {"enabled": True}}
SETUP = {"planning": STEPS, "question_routing": {}, "context_files": {}}
FIRST = [{"name": LOOKUP[0], "parameters": LOOKUP[1]}]
QUESTION = "Which material belongs to the open request?"


def step(*queries: str, tools: Any = ()) -> str:
    return json.dumps({"queries": queries, "tools": list(tools)})


def request(rag: Any, number: int) -> dict[str, Any]:
    return json.loads(rag.gateway.seen[number][1]["content"])


def steps(answer: Any) -> list[dict[str, Any]]:
    return [event for event in answer.trace if event["event"] == "next_step"]


def test_the_second_lookup_uses_the_result_of_the_first(make: Any) -> None:  # noqa: F811
    rag = make(
        plan(["Status", "Material"], [], FIRST), step("open pump steel"), step(), "Steel [S1].", **SETUP
    )
    answer = rag.ask(QUESTION, scope=ALICE)
    assert answer.status == "answered" and rag.gateway.aliases == ["planner"] * 3 + ["ai"]
    assert "can then plan another step" in rag.gateway.seen[0][0]["content"]
    second = request(rag, 1)
    assert '"open"' in second["evidence"][0]["text"] and second["done"]["tools"] == FIRST
    assert second["requirements"] == ["Status", "Material"] and second["steps_left"] == 2
    # Results of every step reach the next one and the answer.
    assert [found["kind"] for found in request(rag, 2)["evidence"]] == ["document", "live_data"]
    assert kinds(answer) == ["document", "live_data"]
    assert [(event["step"], event["query_count"]) for event in steps(answer)] == [(2, 1), (3, 0)]


def test_live_results_of_all_steps_are_kept(make: Any) -> None:  # noqa: F811
    every = [{"name": "all_rfqs", "parameters": {}}]
    rag = make(plan([], [], every), step(tools=FIRST), step(), "Open [S2].", **SETUP)
    answer = rag.ask(QUESTION, scope=ALICE)
    assert [source["source"] for source in answer.sources] == ["all_rfqs", "rfq_status"]


def test_the_step_limit_stops_the_planner(make: Any) -> None:  # noqa: F811
    limited = {**STEPS, "step_by_step": {"enabled": True, "max_steps": 2}}
    rag = make(plan(queries=["pump"]), step("steel"), "Steel [S1].", **{**SETUP, "planning": limited})
    answer = rag.ask(QUESTION, scope=ALICE)
    assert answer.status == "answered" and rag.gateway.aliases == ["planner", "planner", "ai"]
    assert steps(answer)[-1]["reason"] == "step_limit"


def test_a_repeated_lookup_ends_the_steps(make: Any) -> None:  # noqa: F811
    rag = make(plan(queries=["Pump"], tools=FIRST), step("pump", tools=FIRST), "Steel [S1].", **SETUP)
    assert rag.ask(QUESTION, scope=ALICE).status == "answered" and rag.gateway.responses == []


@pytest.mark.parametrize("bad", ["not json", step(tools=[{"name": "drop", "parameters": {}}]), step(" ")])
def test_an_unusable_step_keeps_what_was_found(bad: str, make: Any) -> None:  # noqa: F811
    rag = make(plan(queries=["pump"]), bad, "Steel [S1].", **SETUP)
    answer = rag.ask(QUESTION, scope=ALICE)
    assert answer.status == "answered" and steps(answer)[0]["reason"] == "invalid_plan"


def test_a_step_cannot_reach_a_hidden_record(make: Any) -> None:  # noqa: F811
    hidden = [{"name": "rfq_status", "parameters": {"rfq": "RFQ-2"}}]
    rag = make(plan(queries=["pump"]), step("material of RFQ-2", tools=hidden), "Steel [S1].", **SETUP)
    answer = rag.ask(QUESTION, scope=ALICE)
    assert answer.status == "answered" and kinds(answer) == ["document"]
    assert sum(event["event"] == "access_refused" for event in answer.trace) == 2
    assert not any(event["event"] == "tool_success" for event in answer.trace)
    assert all(source["source"] != "rfq-2.pdf" for source in answer.sources)
    # Without a number, the search itself leaves the hidden document out.
    rag.gateway.responses += [plan(queries=["steel"]), step("quotation pump"), step(), "Steel [S1]."]
    assert "RFQ-2" not in str(rag.ask(QUESTION, scope=ALICE).sources)


def test_guardrails_check_every_step(make: Any) -> None:  # noqa: F811
    bad, fine = '{"unsafe": true, "risk_score": 1}', '{"unsafe": false, "risk_score": 0}'
    safety = {"enabled": True, "model": "judge", "applies_to": ["question"]}
    rag = make(guardrails={"enabled": True, "content_safety": safety}, **SETUP)
    rag.gateway.responses[:] = [fine, plan(queries=[], tools=FIRST), step("something bad"), bad]
    with pytest.raises(GuardrailBlocked):
        rag.ask(QUESTION, scope=ALICE)
    rag = make(
        fine,
        fine,
        guardrails={"enabled": True, "content_safety": {**safety, "applies_to": ["documents"]}},
        **SETUP,
    )
    rag.gateway.responses[:] = [plan(queries=[]), step(tools=FIRST), bad]
    with pytest.raises(GuardrailBlocked):
        rag.ask(QUESTION, scope=ALICE)
    # The planner sees results only after personal data and hidden patterns are gone.
    rag = make(guardrails={"enabled": True, "redact_patterns": ["open"]}, **SETUP)
    rag.gateway.responses[:] = [plan(queries=[], tools=FIRST), step(), "Unknown [S1]."]
    rag.ask("Status?", scope=ALICE)
    assert "[REDACTED]" in str(request(rag, 1)["evidence"]) and "open" not in str(request(rag, 1)["evidence"])


def test_steps_stay_inside_the_route_and_simple_routes_have_none(make: Any) -> None:  # noqa: F811
    routes = {
        "sql_plan": {"description": "x", "use": ["sql"], "plan": True},
        "documents": {"description": "x", "use": ["documents"]},
    }
    rag = make(
        route("sql_plan"),
        plan(queries=[], tools=FIRST),
        step("pump"),
        "Open [S1].",
        routes=routes,
        planning=STEPS,
    )
    answer = rag.ask(QUESTION, scope=ALICE)
    assert steps(answer)[0]["reason"] == "invalid_plan" and kinds(answer) == ["live_data"]
    assert request(rag, 2)["documents_enabled"] is False
    rag.gateway.responses += [route("documents"), "Steel [S1]."]
    assert steps(rag.ask(QUESTION, scope=ALICE)) == [] and rag.gateway.responses == []


def test_a_caller_who_chose_the_queries_keeps_that_choice(make: Any) -> None:  # noqa: F811
    rag = make(plan(queries=[]), step(tools=FIRST), "Open [S1].", **SETUP)
    calls = [ToolCall(name="all_rfqs", parameters={})]
    answer = rag.ask(QUESTION, scope=ALICE, tool_calls=calls)
    assert [source["source"] for source in answer.sources] == ["all_rfqs"]


def test_a_stopped_step_continues_without_repeating_the_first(make: Any) -> None:  # noqa: F811
    rag = make(
        plan(queries=[], tools=FIRST),
        IntegrationError("Down"),
        step("pump steel"),
        step(),
        "Steel [S1].",
        **SETUP,
    )
    stopped = rag.ask(QUESTION, scope=ALICE)
    assert stopped.status == "source_unavailable"
    answer = rag.resume(stopped.request_id, scope=ALICE)
    assert answer.status == "answered" and kinds(answer) == ["document", "live_data"]
    assert sum(event["event"] == "tool_success" for event in answer.trace) == 1


def test_a_later_step_can_have_sql_written(tmp_path: Any, monkeypatch: Any) -> None:
    from test_written_sql import ASK, GOOD, MINE, shop
    from test_written_sql import make as sql

    settings = shop(
        tmp_path, monkeypatch, "both", live={"auto_route": False}, planning={**STEPS, "model": "ai"}
    )
    wanted = json.loads(ASK)["tools"]
    bolt = [{"name": "stock", "parameters": {"item": "bolt"}}]
    with sql(
        tmp_path, settings, plan(queries=[], tools=bolt), step(tools=wanted), GOOD, step(), "12 [S2]."
    ) as rag:
        answer = rag.ask("Bolts and total?", scope=MINE)
        assert [source["source"] for source in answer.sources] == ["stock", "write_sql"]


def test_settings(tmp_path: Any, make: Any) -> None:  # noqa: F811
    with pytest.raises(ValidationError, match="requires planning"):
        make(**{**SETUP, "planning": {"step_by_step": {"enabled": True}}})
    base = {
        "RAG_POSTGRES_URL": FILLED["RAG_POSTGRES_URL"],
        "RAG_AI_MODEL": "openai/a",
        "RAG_SEARCH_ENABLED": "true",
    }
    planning = load_config(folder(tmp_path / "a", **base, RAG_PLANNING_ENABLED="true")).planning
    assert not planning.step_by_step.enabled
    on = {"RAG_PLANNING_ENABLED": "true", "RAG_PLANNING_STEPS_ENABLED": "true", "RAG_PLANNING_MAX_STEPS": "4"}
    planning = load_config(folder(tmp_path / "b", **base, **on)).planning
    assert planning.step_by_step.enabled and planning.step_by_step.max_steps == 4
