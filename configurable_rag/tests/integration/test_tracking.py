"""The required PostgreSQL: shared chats, the audit trail and table upgrades on a real server."""

from __future__ import annotations

import json
import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterator

import pytest
import sqlalchemy as sa
from conftest import ScriptedGateway, evaluation

import configurable_rag.tracking as tracking
from configurable_rag import Config, Rag
from configurable_rag.errors import AccessDenied, Busy, ConfigurationError, IntegrationError

from .conftest import require_env

pytestmark = pytest.mark.integration
SCOPE = {"tenant": "A", "user": "alice"}


@pytest.fixture
def settings() -> Iterator[dict[str, Any]]:
    require_env("RAG_TEST_POSTGRES_URL")
    values = {
        "tracking": {"connection_env": "RAG_TEST_POSTGRES_URL", "namespace": "it_" + uuid.uuid4().hex[:12]},
        "models": {"primary": {"model": "openai/a"}, "judge": {"model": "openai/b"}},
        "storage": {"enabled": True, "path": "corpus.db"},
        "ingestion": {"enabled": True},
        "retrieval": {"enabled": True},
        "generation": {"enabled": True, "model": "primary"},
        "sessions": {"enabled": True, "scope_fields": ["tenant", "user"], "rewrite_model": "judge"},
        "monitoring": {"enabled": True},
        "feedback": {"enabled": True},
        "metadata": {"fields": {"tenant": {"type": "string", "required": True}}, "scope_fields": ["tenant"]},
    }
    yield values
    store = tracking.create_tracking(Config.model_validate(values))
    with store.engine.begin() as con:
        if sa.inspect(con).has_table(store.requests.name):
            store._forget_steps(con, list(con.scalars(sa.select(store.requests.c.id))))
        for table in ("feedback", "requests", "sessions", "checkpoints", "schema_version"):
            con.execute(sa.text(f"DROP TABLE IF EXISTS {values['tracking']['namespace']}_{table}"))
    store.close()


def server(settings: dict[str, Any], folder: Path, responses: list[Any]) -> Rag:
    """A separate installation: its own folder, clients and search index, sharing only PostgreSQL."""
    folder.mkdir(exist_ok=True)
    rag = Rag(Config.model_validate(settings), folder, gateway=ScriptedGateway(responses))
    rag.initialize()
    rag.ingest_text("Annual leave is 20 days.", document_id="policy", source="policy", scope=SCOPE)
    return rag


def test_chat_continues_on_another_server(settings: dict[str, Any], tmp_path: Path) -> None:
    with server(settings, tmp_path / "one", ["20 days [S1]"]) as one:
        first = one.ask("How much annual leave?", scope=SCOPE, session_id="chat")
    # The first server is gone. The second one must rewrite the follow-up using the first turn.
    with server(settings, tmp_path / "two", ["Who approves annual leave?", "20 days [S1]"]) as two:
        second = two.ask("Who approves it?", scope=SCOPE, session_id="chat")
        assert first.status == second.status == "answered"
        assert two._gateway.aliases == ["judge", "primary"]
        turns = two.history("chat", scope=SCOPE)
        assert [turn["question"] for turn in turns] == ["How much annual leave?", "Who approves it?"]
        assert two.history("chat", scope={**SCOPE, "user": "bob"}) == []
        row = two.audit(scope=SCOPE, request_id=second.request_id)[0]
        assert row["resolved_question"] == "Who approves annual leave?" and row["model"] == "primary"
        assert row["sources"][0]["source"] == "policy" and row["scope"] == SCOPE
        assert row["latency_seconds"] > 0 and row["model_calls"] == 2


def test_one_turn_at_a_time_across_servers(settings: dict[str, Any], tmp_path: Path) -> None:
    config = Config.model_validate(settings)
    stores = [tracking.create_tracking(config) for _ in range(8)]
    barrier = threading.Barrier(len(stores))

    def claim(store: tracking.TrackingStore) -> str:
        barrier.wait(timeout=10)
        try:
            store.acquire("chat", 30)  # also races to create the tables
            return "claimed"
        except Busy:
            return "busy"

    try:
        with ThreadPoolExecutor(len(stores)) as pool:
            outcomes = list(pool.map(claim, stores))
        assert sorted(outcomes) == ["busy"] * 7 + ["claimed"]
        with pytest.raises(Busy):
            stores[0].delete_session("chat")
        with stores[0].exclusive("job"):
            with pytest.raises(Busy):
                with stores[1].exclusive("job"):
                    pass
        with stores[1].exclusive("job"):
            pass
    finally:
        for store in stores:
            store.close()


def test_every_outcome_is_in_the_audit_trail(settings: dict[str, Any], tmp_path: Path) -> None:
    responses = ["20 days [S1]", IntegrationError("down"), RuntimeError("bug")]
    with server(settings, tmp_path, responses) as rag:
        rag.ask("annual leave", scope=SCOPE)
        rag.ask("annual leave", scope=SCOPE)
        with pytest.raises(RuntimeError):
            rag.ask("annual leave", scope=SCOPE)
        with pytest.raises(AccessDenied):
            rag.ask("annual leave", scope={})
        rag.retrieve("nul \x00 and surrogate \ud800 leave", scope=SCOPE)
        rag.delete("policy", scope=SCOPE)
        found = [(row["operation"], row["status"]) for row in rag.audit(all_scopes=True)]
        assert found == [
            ("delete", "ok"),
            ("retrieve", "ok"),
            ("ask", "AccessDenied"),
            ("ask", "RuntimeError"),
            ("ask", "source_unavailable"),
            ("ask", "answered"),
            ("ingest", "ok"),
        ]
        assert "down" in json.dumps(rag.audit(scope=SCOPE, limit=5)[3]["trace"])
        totals = rag.metrics(scope=SCOPE)
        assert totals["requests"] == 3 and totals["abstentions"] == 2
        assert 0 < totals["mean_latency_seconds"] and 0 < totals["p95_latency_seconds"]


def test_deleting_a_chat_removes_its_text_but_not_the_record(
    settings: dict[str, Any], tmp_path: Path
) -> None:
    with server(settings, tmp_path, ["20 days [S1]"]) as rag:
        answer = rag.ask("private question about leave", scope=SCOPE, session_id="chat")
        rag.submit_feedback({"request_id": answer.request_id, "rating": "helpful"}, scope=SCOPE)
        rag.delete_session("chat", scope=SCOPE)
        # A write that was still on its way when the chat was deleted must not bring the text back.
        rag.tracking.finish(answer.request_id, [{"event": "x"}], {"answer": "late", "status": "answered"})
        row = rag.audit(scope=SCOPE, request_id=answer.request_id)[0]
        assert row["status"] == "answered" and row["sources"]
        assert row["question"] is None and row["answer"] is None and not row["trace"]
        with rag.tracking.engine.connect() as con:
            left = con.execute(sa.select(sa.func.count()).select_from(rag.tracking.feedback_table)).scalar()
        assert left == 0


def test_tables_upgrade_once_and_refuse_a_newer_layout(settings: dict[str, Any], monkeypatch: Any) -> None:
    config = Config.model_validate(settings)
    old = tracking.create_tracking(config)
    old.start("kept", "ask", {}, question="before the upgrade")
    monkeypatch.setattr(
        tracking, "MIGRATIONS", [*tracking.MIGRATIONS, ("ALTER TABLE {ns}_requests ADD COLUMN extra TEXT",)]
    )
    servers = [tracking.create_tracking(config) for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda store: store.prepare(), servers))
    assert servers[0].audit({})[0]["question"] == "before the upgrade"
    monkeypatch.setattr(tracking, "MIGRATIONS", tracking.MIGRATIONS[:1])
    behind = tracking.create_tracking(config)
    with pytest.raises(ConfigurationError, match="newer package version"):
        behind.prepare()
    for store in (old, behind, *servers):
        store.close()


def test_retention_removes_old_records(settings: dict[str, Any]) -> None:
    store = tracking.create_tracking(Config.model_validate(settings))
    store.start("old", "ask", {})
    store.start("new", "ask", {})
    store.feedback(tracking.FeedbackInput(request_id="old", rating="helpful"), {})
    with store.engine.begin() as con:
        con.execute(
            sa.text(
                f"UPDATE {store.requests.name} SET created_at = now() - interval '366 days' WHERE id='old'"
            )
        )
    store._purged = 0.0
    store._purge()
    assert [row["id"] for row in store.audit({})] == ["new"]
    store.close()


def test_outage_refuses_the_request_before_any_model_call(
    settings: dict[str, Any], tmp_path: Path, monkeypatch: Any
) -> None:
    monkeypatch.setenv("RAG_TEST_POSTGRES_DOWN", "postgresql://u:secret@127.0.0.1:1/x")
    settings = {**settings, "tracking": {"connection_env": "RAG_TEST_POSTGRES_DOWN", "timeout_seconds": 1}}
    gateway = ScriptedGateway(["never used"])
    with Rag(Config.model_validate(settings), tmp_path, gateway=gateway) as rag:
        with pytest.raises(IntegrationError) as caught:
            rag.ask("annual leave", scope=SCOPE)
    assert not gateway.aliases and "secret" not in str(caught.value)


def test_two_api_servers_share_a_chat(settings: dict[str, Any], tmp_path: Path, monkeypatch: Any) -> None:
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    monkeypatch.setenv("KEY", "test")
    replies = ["20 days [S1]", "Who approves annual leave?", "20 days [S1]"]
    monkeypatch.setattr("configurable_rag.pipeline.LiteLLMGateway", lambda config: ScriptedGateway(replies))
    clients = []
    for name in ("one", "two"):
        server(settings, tmp_path / name, []).close()
        api = {"enabled": True, "api_key_env": "KEY", "trusted_scope": SCOPE}
        path = tmp_path / name / "rag.yaml"
        path.write_text(json.dumps({**settings, "api": api}))
        clients.append(TestClient(create_app(path), headers={"Authorization": "Bearer test"}))
    with clients[0] as one, clients[1] as two:
        first = one.post("/ask", json={"question": "How much leave?", "session_id": "chat"})
        second = two.post("/ask", json={"question": "Who approves it?", "session_id": "chat"})
        assert first.json()["status"] == second.json()["status"] == "answered", second.text
        assert len(one.get("/sessions/chat").json()["turns"]) == 2
        assert two.get("/metrics").json()["requests"] == 2


def test_another_server_resumes_a_stopped_request(settings: dict[str, Any], tmp_path: Path) -> None:
    class Crash(BaseException):
        pass

    config = Config.model_validate(settings)
    store = tracking.create_tracking(config)
    judged = {"confidence": {"enabled": True, "evaluator_model": "judge"}}
    settings = {**settings, **judged}
    with server(settings, tmp_path / "one", ["20 days\ud800 [S1]", Crash()]) as one:
        with pytest.raises(Crash):
            one.ask("How much annual leave?", scope=SCOPE, session_id="chat", request_id="crash-0001")
    with store.engine.begin() as con:
        con.execute(store.requests.update().values(status="started", trace=None))  # as after a real crash

    steps = sa.text("SELECT count(*) FROM checkpoints WHERE thread_id = 'crash-0001'")
    with server(settings, tmp_path / "two", [evaluation("20 days? [S1]")]) as two:
        with store.engine.connect() as con:
            assert con.execute(steps).scalar() > 0
        # The answer was already written, so only the check runs.
        answer = two.resume("crash-0001", scope=SCOPE)
        assert answer.status == "answered" and two._gateway.aliases == ["judge"]
        assert answer.model_calls == 2 and answer.model == "primary"
        assert [turn["answer"] for turn in two.history("chat", scope=SCOPE)] == [answer.answer]
        with store.engine.connect() as con:
            assert con.execute(steps).scalar() == 0
    store.close()


def test_only_one_server_resumes(settings: dict[str, Any], tmp_path: Path) -> None:
    down = IntegrationError("Model down")
    with server(settings, tmp_path / "one", [down, *["20 days [S1]"] * 6]) as one:
        failed = one.ask("How much annual leave?", scope=SCOPE)

        def attempt(_: int) -> str:
            try:
                return one.resume(failed.request_id, scope=SCOPE).status
            except (Busy, ConfigurationError) as exc:
                return type(exc).__name__

        with ThreadPoolExecutor(6) as pool:
            outcomes = list(pool.map(attempt, range(6)))
        assert outcomes.count("answered") == 1 and len(one._gateway.aliases) == 2


def test_servers_create_the_workflow_tables_together(settings: dict[str, Any], monkeypatch: Any) -> None:
    """In a schema of its own, which also proves that the address can choose one."""
    config, schema = Config.model_validate(settings), "it_" + uuid.uuid4().hex[:12]
    owner = tracking.create_tracking(config)
    with owner.engine.begin() as con:
        con.execute(sa.text(f"CREATE SCHEMA {schema}"))
    address = os.environ["RAG_TEST_POSTGRES_URL"]
    with monkeypatch.context() as patch:
        patch.setenv("RAG_TEST_POSTGRES_URL", f"{address}?options=-csearch_path%3D{schema}")
        stores = [tracking.create_tracking(config) for _ in range(6)]
    try:
        with ThreadPoolExecutor(6) as pool:
            assert all(pool.map(lambda store: store.saver() is not None, stores))
        with owner.engine.connect() as con:
            tables = sa.inspect(con).get_table_names(schema=schema)
        assert "checkpoints" in tables and settings["tracking"]["namespace"] + "_requests" in tables
    finally:
        for store in stores:
            store.close()
        with owner.engine.begin() as con:
            con.execute(sa.text(f"DROP SCHEMA {schema} CASCADE"))
        owner.close()
