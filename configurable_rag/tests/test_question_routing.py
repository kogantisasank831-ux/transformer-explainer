"""Question routing: each kind of question goes to its own sources, and the planner runs only where it is wanted."""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from test_context_files import Listening
from test_intelligence import plan, review
from test_settings import FILLED, clean_environment, folder  # noqa: F401

from configurable_rag import Condition, Config, Rag, ToolCall
from configurable_rag.config import load_config, read_yaml
from configurable_rag.errors import AccessDenied, ConfigurationError, FeatureDisabled, GuardrailBlocked
from configurable_rag.settings import DEFAULT_ROUTES

ROOT = Path(__file__).resolve().parents[1]
ALICE = {"user_id": "alice"}
STATUS = "What is the status of RFQ-1?"


def route(name: str | None, *tools: tuple[str, dict[str, Any]], ask: str | None = None) -> str:
    calls = [{"name": tool, "parameters": parameters} for tool, parameters in tools]
    return json.dumps({"route": name, "tools": calls, "clarification_question": ask})


LOOKUP = ("rfq_status", {"rfq": "RFQ-1"})


@pytest.fixture
def make(tmp_path: Path, monkeypatch: Any) -> Any:
    """A project with SQL, documents and a context file. Pump quotation RFQ-2 is hidden from Alice."""
    database = tmp_path / "shop.db"
    with sqlite3.connect(database) as con:
        con.execute("CREATE TABLE rfq (id TEXT, owner TEXT, status TEXT)")
        con.execute("INSERT INTO rfq VALUES ('RFQ-1', 'alice', 'open'), ('RFQ-1', 'bob', 'lost')")
    monkeypatch.setenv("SHOP_URL", f"sqlite:///{database}")
    (tmp_path / "context").mkdir()
    (tmp_path / "context/house.md").write_text("House rule: every offer needs a second reader.")
    made: list[Rag] = []

    def build(*responses: Any, routes: Any = None, **more: Any) -> Rag:
        settings: dict[str, Any] = {
            "models": {name: {"model": f"openai/{name}"} for name in ("ai", "router", "planner", "judge")},
            "storage": {"enabled": True, "path": "corpus.db"},
            "ingestion": {"enabled": True},
            "retrieval": {"enabled": True},
            "context_files": {"enabled": True},
            "generation": {"enabled": True, "model": "ai"},
            "access": {"enabled": True, "record_field": "rfq_id", "record_pattern": "RFQ-[0-9]+"},
            "live_data": {
                "enabled": True,
                "sources": {"shop": {"dialect": "sqlite", "connection_env": "SHOP_URL"}},
                "tools": {
                    "rfq_status": {
                        "source": "shop",
                        "description": "Status of one RFQ",
                        "sql": "SELECT status FROM rfq WHERE id = :rfq AND owner = :user_id",
                        "parameters": {
                            "rfq": {"type": "string"},
                            "user_id": {"type": "string", "source": "scope"},
                        },
                    },
                    "all_rfqs": {"source": "shop", "description": "Every RFQ", "sql": "SELECT id FROM rfq"},
                },
            },
            "planning": {"enabled": True, "model": "planner"},
            "question_routing": {
                "enabled": True,
                "model": "router",
                "routes": routes or copy.deepcopy(DEFAULT_ROUTES),
            },
            **more,
        }
        rag = Rag(Config.model_validate(settings), tmp_path, gateway=Listening(list(responses)))
        made.append(rag)
        rag.initialize()
        for number, people in (("1", ["alice"]), ("2", ["bob"])):
            rag.ingest_text(
                f"The pump quotation RFQ-{number} asks for steel.",
                document_id=f"rfq-{number}",
                source=f"rfq-{number}.pdf",
                metadata={"allowed_people": people, "rfq_id": f"RFQ-{number}"},
            )
        return rag

    yield build
    for rag in made:
        rag.close()


def kinds(answer: Any) -> list[str]:
    return [source["kind"] for source in answer.sources]


def no_search(rag: Rag, monkeypatch: Any) -> None:
    monkeypatch.setattr(rag, "retrieve", lambda *a, **k: pytest.fail("No document search on this route"))


def test_a_status_question_goes_straight_to_sql(make: Any, monkeypatch: Any) -> None:
    rag = make(route("live_data", LOOKUP), "It is open [S1].")
    no_search(rag, monkeypatch)
    answer = rag.ask(STATUS, scope=ALICE)
    assert (answer.status, answer.route, answer.basis) == ("answered", "live_data", "sources")
    # One call to choose the route and its query, one to answer. No planner and no context files.
    assert rag.gateway.aliases == ["router", "ai"] and kinds(answer) == ["live_data"]
    assert json.loads(answer.sources[0]["text"])["rows"] == [{"status": "open"}]
    assert "House rule" not in str(rag.gateway.seen[1])


def test_a_general_question_is_answered_without_sources_and_says_so(make: Any, monkeypatch: Any) -> None:
    confidence = {"enabled": True, "evaluator_model": "judge"}
    rag = make(route("general_knowledge"), "A purchase order is an order.", confidence=confidence)
    no_search(rag, monkeypatch)
    answer = rag.ask("What is a PO?", scope=ALICE)
    assert (answer.status, answer.route, answer.basis) == ("answered", "general_knowledge", "model_knowledge")
    assert answer.sources == () and rag.gateway.aliases == ["router", "ai"]
    assert answer.answer == f"A purchase order is an order.\n\n{DEFAULT_ROUTES['general_knowledge']['note']}"
    assert "evidence" not in rag.gateway.seen[1][1]["content"]
    row = rag.audit(scope=ALICE, limit=1)[0]
    assert any(event.get("route") == "general_knowledge" for event in row["trace"])


def test_an_invented_source_is_refused(make: Any) -> None:
    rag = make(route("general_knowledge"), "An order [S1].")
    assert rag.ask("What is a PO?", scope=ALICE).status == "insufficient_evidence"


def test_the_model_can_hand_a_question_back_to_the_sources(make: Any) -> None:
    rag = make(route("general_knowledge"), "NEEDS_SOURCES", plan(queries=["pump steel"]), "Steel [S2].")
    answer = rag.ask("Which material does the pump need?", scope=ALICE)
    assert (answer.status, answer.route, answer.basis) == ("answered", None, "sources")
    assert rag.gateway.aliases == ["router", "ai", "planner", "ai"]
    assert kinds(answer) == ["context_file", "document"] and "RFQ-2" not in str(answer.sources)


def test_only_a_route_with_a_plan_uses_the_planner(make: Any) -> None:
    rag = make(route("documents"), "Steel [S2].")
    assert rag.ask("Which material?", scope=ALICE).route == "documents"
    assert rag.gateway.aliases == ["router", "ai"]
    tools = [{"name": LOOKUP[0], "parameters": LOOKUP[1]}]
    parts = ["Status of RFQ-1", "Material of RFQ-1"]
    rag.gateway.responses += [route("complex"), plan(parts, ["pump steel"], tools), "Open [S3], steel [S2]."]
    answer = rag.ask("Status and material of RFQ-1?", scope=ALICE)
    assert answer.status == "answered" and rag.gateway.aliases[2:] == ["router", "planner", "ai"]
    assert kinds(answer) == ["context_file", "document", "live_data"]
    assert json.loads(rag.gateway.seen[-1][1]["content"])["parts_to_answer"] == parts


def test_the_planner_stays_inside_the_route(make: Any) -> None:
    routes = {"sql_plan": {"description": "x", "use": ["sql"], "queries": ["rfq_status"], "plan": True}}
    for given in (
        plan(queries=["pump"]),
        plan(queries=[], tools=[{"name": "all_rfqs", "parameters": {}}]),
    ):
        rag = make(route("sql_plan"), given, routes=routes)
        assert rag.ask("Everything?", scope=ALICE).status == "invalid_plan"
        request = json.loads(rag.gateway.seen[1][1]["content"])
        assert list(request["allowed_tools"]) == ["rfq_status"] and request["documents_enabled"] is False
        assert "files_always_given" not in request


def test_a_missing_part_is_not_searched_outside_the_route(make: Any, monkeypatch: Any) -> None:
    rag = make(
        route("live_data", LOOKUP),
        review([("missing", [])]),
        evidence_check={"enabled": True, "model": "judge"},
        followup_retrieval={"enabled": True},
    )
    no_search(rag, monkeypatch)
    assert rag.ask(STATUS, scope=ALICE).status == "insufficient_evidence"
    assert json.loads(rag.gateway.seen[1][1]["content"])["max_followup_queries"] == 0


@pytest.mark.parametrize(
    "choice",
    [
        route(None),
        route("no_such_route"),
        "not json",
        route("live_data"),  # only SQL, but no query
        route("documents", LOOKUP),  # a query of another route
        route("live_data", ("rfq_status", {"rfq": 1})),
    ],
)
def test_without_a_usable_route_every_source_may_be_used(choice: str, make: Any) -> None:
    rag = make(choice, plan(queries=["pump steel"]), "Steel [S2].")
    answer = rag.ask("Which material?", scope=ALICE)
    assert (answer.status, answer.route) == ("answered", None)
    assert rag.gateway.aliases == ["router", "planner", "ai"]


def test_a_route_can_ask_for_what_is_missing(make: Any) -> None:
    rag = make(route("live_data", ask="Which RFQ do you mean?"))
    answer = rag.ask("What is the status?", scope=ALICE)
    assert (answer.status, answer.answer, answer.basis) == (
        "needs_clarification",
        "Which RFQ do you mean?",
        None,
    )


def test_access_is_checked_before_the_route_is_chosen(make: Any) -> None:
    rag = make()
    with pytest.raises(AccessDenied, match="RFQ-2 does not exist"):
        rag.ask("What is the status of RFQ-2?", scope=ALICE)
    with pytest.raises(AccessDenied):
        rag.ask("What is a PO?")
    with pytest.raises(AccessDenied, match="RFQ-2 does not exist"):
        rag.try_route("What is the status of RFQ-2?", scope=ALICE)
    assert rag.gateway.aliases == []


def test_guardrails_run_on_every_route(make: Any) -> None:
    rules = {"enabled": True, "redact_types": ["email"], "message": "No."}
    bad, fine = '{"unsafe": true, "risk_score": 1}', '{"unsafe": false, "risk_score": 0}'
    rag = make(route("general_knowledge"), "Ask a@b.example.", guardrails=rules)
    assert "[REDACTED]" in rag.ask("What is a PO?", scope=ALICE).answer
    for guard in ({"applies_to": ["question"]}, {"applies_to": ["answer"]}):
        rag = make(guardrails={**rules, "content_safety": {"enabled": True, "model": "judge", **guard}})
        for picked in (route("general_knowledge"), route("live_data", LOOKUP)):
            before = guard["applies_to"] == ["question"]
            rag.gateway.responses[:] = [bad] if before else [picked, "Bad.", bad]
            with pytest.raises(GuardrailBlocked, match="No."):
                rag.ask(STATUS, scope=ALICE)
            assert rag.gateway.responses == []  # a refused question reaches no other model
    documents = {"enabled": True, "model": "judge", "applies_to": ["documents"]}
    rag = make(fine, fine, guardrails={**rules, "content_safety": documents})
    rag.gateway.responses[:] = [route("live_data", LOOKUP), bad]
    with pytest.raises(GuardrailBlocked):
        rag.ask(STATUS, scope=ALICE)


def test_a_caller_who_chose_already_is_not_routed(make: Any) -> None:
    rag = make(plan(queries=[]), "Open [S2].")
    answer = rag.ask(STATUS, scope=ALICE, tool_calls=[ToolCall(name=LOOKUP[0], parameters=LOOKUP[1])])
    assert answer.route is None and rag.gateway.aliases == ["planner", "ai"]


def test_a_filter_rules_out_general_knowledge(make: Any) -> None:
    rag = make(route("general_knowledge"), plan(queries=["pump"]), "Steel [S2].")
    only = Condition(field="rfq_id", op="eq", value="RFQ-1")
    answer = rag.ask("Material?", scope=ALICE, filters=only)
    assert answer.basis == "sources"
    assert "general_knowledge" not in json.loads(rag.gateway.seen[0][1]["content"])["routes"]


def test_json_answers_work_without_sources(make: Any, tmp_path: Path) -> None:
    (tmp_path / "answer.json").write_text('{"type": "object", "required": ["text"]}')
    output = {"enabled": True, "schema_file": "answer.json", "provider_enforcement": True}
    rag = make(route("general_knowledge"), '{"text": "An order"}', structured_output=output)
    answer = rag.ask("What is a PO?", scope=ALICE)
    assert answer.structured_output == {"text": "An order"} and json.loads(answer.answer)
    assert answer.basis == "model_knowledge"


def test_a_stopped_question_keeps_its_route(make: Any) -> None:
    from configurable_rag.errors import IntegrationError

    for picked, text in (
        (route("general_knowledge"), "An order."),
        (route("live_data", LOOKUP), "Open [S1]."),
    ):
        rag = make(picked, IntegrationError("Model down"), text)
        stopped = rag.ask(STATUS, scope=ALICE)
        assert stopped.status == "source_unavailable"
        answer = rag.resume(stopped.request_id, scope=ALICE)
        assert answer.status == "answered" and answer.route == json.loads(picked)["route"]
        assert rag.gateway.aliases == ["router", "ai", "ai"]


def test_a_route_can_be_tried(make: Any) -> None:
    rag = make(route("live_data", LOOKUP))
    tried = rag.try_route(STATUS, scope=ALICE)
    assert tried["route"] == "live_data" and tried["tools"][0]["name"] == "rfq_status"
    with pytest.raises(FeatureDisabled):
        make(question_routing={}).try_route("x")


@pytest.mark.parametrize(
    ("routes", "more", "problem"),
    [
        ({"a": {"description": "x", "use": ["model", "sql"]}}, {}, "no sources and no plan"),
        ({"a": {"description": "x", "use": ["documents"], "queries": ["rfq_status"]}}, {}, "must use sql"),
        ({"a": {"description": "x", "use": ["sql"], "queries": ["typo"]}}, {}, "unknown queries: typo"),
        (
            {"a": {"description": "x", "use": ["files"]}},
            {"context_files": {}},
            "uses files, which is switched off",
        ),
        (None, {"planning": {}}, "route complex has plan"),
        ({"a": {"description": "x", "use": []}}, {}, "at least 1"),
    ],
)
def test_mistakes_in_routes_are_named(routes: Any, more: Any, problem: str, make: Any) -> None:
    with pytest.raises(ValidationError, match=problem):
        make(routes=routes, **more)


# Settings


BASE = {
    "RAG_POSTGRES_URL": FILLED["RAG_POSTGRES_URL"],
    "RAG_AI_MODEL": "openai/a",
    "RAG_QUESTION_ROUTING_ENABLED": "true",
}
SQL = {"RAG_MARIADB_ENABLED": "true", "RAG_MARIADB_URL": FILLED["RAG_MARIADB_URL"]}


def test_the_example_file_is_the_default() -> None:
    assert read_yaml(ROOT / "examples/starter/config/routes.yaml") == {"routes": DEFAULT_ROUTES}


def test_routes_follow_the_parts_that_are_on(tmp_path: Path) -> None:
    cfg = load_config(folder(tmp_path / "a", **BASE, RAG_SEARCH_ENABLED="true"))
    assert {name: route.use for name, route in cfg.question_routing.routes.items()} == {
        "documents": ["documents"],
        "general_knowledge": ["model"],
    }
    assert cfg.question_routing.model == "ai" and not cfg.planning.enabled
    models = {"RAG_PLANNING_MODEL": "openai/p", "RAG_ROUTER_MODEL": "openai/r"}
    cfg = load_config(folder(tmp_path / "b", **BASE, **SQL, **models, RAG_PLANNING_ENABLED="true"))
    assert cfg.question_routing.routes["complex"].use == ["sql"]
    assert (cfg.planning.model, cfg.question_routing.model) == ("planner", "router")
    assert (cfg.models["planner"].model, cfg.models["router"].model) == ("openai/p", "openai/r")


def test_the_planner_has_its_own_model_without_routing(tmp_path: Path) -> None:
    values = {**BASE, **SQL, "RAG_QUESTION_ROUTING_ENABLED": "false", "RAG_PLANNING_ENABLED": "true"}
    assert load_config(folder(tmp_path / "a", **values)).planning.model == "ai"
    cfg = load_config(folder(tmp_path / "b", **values, RAG_PLANNING_MODEL="openai/p"))
    assert cfg.planning.model == "planner" and cfg.generation.model == "ai"


def test_own_routes_come_from_the_file(tmp_path: Path) -> None:
    path = folder(tmp_path / "a", **BASE, **SQL)
    (path / "config").mkdir()
    text = (
        "routes:\n  stock:\n    description: Stock\n    use: [sql]\n    queries: [stock]\n"
        "  staff:\n    description: Staff\n    use: [sql]\n    queries: [staff]\n"
    )
    (path / "config/routes.yaml").write_text(text)
    # The PostgreSQL database with the query staff is off.
    assert list(load_config(path).question_routing.routes) == ["stock"]
    (path / "config/routes.yaml").write_text(text.replace("[stock]", "[stok]"))
    with pytest.raises(ConfigurationError, match="unknown queries: stok"):
        load_config(path)
    (path / "config/routes.yaml").write_text("routes:\n  a:\n    description: x\n    use: [documents]\n")
    with pytest.raises(ConfigurationError, match="needs a route"):
        load_config(path)
    (path / ".env").write_text((path / ".env").read_text() + "RAG_ROUTES_FILE=missing.yaml\n")
    with pytest.raises(ConfigurationError, match="missing.yaml"):
        load_config(path)
