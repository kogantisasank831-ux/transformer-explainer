"""Documents that only some people may see: the names are added at ingestion and checked before every search."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from conftest import ScriptedGateway
from pydantic import ValidationError

from configurable_rag import Condition, Config, Group, Rag
from configurable_rag.errors import AccessDenied, ConfigurationError

ACCESS = {"enabled": True, "record_field": "rfq_id", "record_pattern": "RFQ-[0-9]+"}


def config(**more: Any) -> dict[str, Any]:
    return {
        "storage": {"enabled": True, "path": "corpus.db"},
        "ingestion": {"enabled": True},
        "retrieval": {"enabled": True},
        "access": ACCESS,
        **more,
    }


def fill(rag: Rag) -> Rag:
    rag.initialize()
    for number, people in (("1", ["alice", "bob"]), ("2", ["bob"])):
        rag.ingest_text(
            f"The pump quotation RFQ-{number} costs {number}000 euros.",
            document_id=f"quote-{number}",
            source=f"quote-{number}.pdf",
            metadata={"allowed_people": people, "rfq_id": f"RFQ-{number}"},
        )
    rag.ingest_text(
        "Every pump quotation needs two offers.",
        document_id="policy",
        source="policy.md",
        metadata={"allowed_people": ["*"]},
    )
    return rag


@pytest.fixture
def rag(tmp_path: Path) -> Any:
    with Rag(Config.model_validate(config()), tmp_path) as made:
        yield fill(made)


def seen(rag: Rag, person: str, question: str = "pump quotation", **more: Any) -> set[str]:
    return {hit.chunk.source for hit in rag.retrieve(question, scope={"user_id": person}, **more)}


def test_each_person_finds_only_their_documents(rag: Rag) -> None:
    assert seen(rag, "alice") == {"quote-1.pdf", "policy.md"}
    assert seen(rag, "bob") == {"quote-1.pdf", "quote-2.pdf", "policy.md"}
    for other in ("carol", "Alice", "alic", "alice,bob"):
        assert seen(rag, other) == {"policy.md"}


def test_a_question_without_a_person_is_refused(rag: Rag) -> None:
    for scope in (None, {}, {"user_id": ""}, {"user_id": "*"}, {"user_id": ["alice"]}, {"user_id": " alice"}):
        with pytest.raises(AccessDenied, match="user_id must name the person"):
            rag.retrieve("pump", scope=scope)


def test_a_named_record_is_checked_before_the_search(rag: Rag, monkeypatch: Any) -> None:
    assert "quote-1.pdf" in seen(rag, "alice", "What does rfq-1 cost?")
    searched: list[Any] = []
    monkeypatch.setattr(rag.store, "search", lambda *args: searched.append(args) or [])
    messages = []
    for number in ("2", "77"):  # one that others may see, and one that does not exist
        with pytest.raises(AccessDenied) as refused:
            seen(rag, "alice", f"Compare RFQ-1 with RFQ-{number}")
        messages.append(str(refused.value).replace(f"RFQ-{number}", "it"))
    assert messages[0] == messages[1] and "do not have access" in messages[0]
    either = Group(
        op="or",
        conditions=[
            Condition(field="rfq_id", value="RFQ-1"),
            Condition(field="rfq_id", op="in", value=["RFQ-2"]),
        ],
    )
    for filters in (Condition(field="rfq_id", value="RFQ-2"), either):
        with pytest.raises(AccessDenied, match="RFQ-2"):
            seen(rag, "alice", filters=filters)
    assert searched == []


def test_nobody_learns_who_else_may_see_a_document(rag: Rag) -> None:
    hits = rag.retrieve("pump", scope={"user_id": "alice"})
    assert hits and all("allowed_people" not in hit.chunk.metadata for hit in hits)
    with pytest.raises(AccessDenied):
        seen(rag, "alice", filters=Condition(field="allowed_people", value="bob"))


def test_adding_a_document_again_changes_who_may_see_it(rag: Rag) -> None:
    rag.ingest_text(
        "The pump quotation RFQ-1 costs 1000 euros.",
        document_id="quote-1",
        source="quote-1.pdf",
        metadata={"allowed_people": ["carol"], "rfq_id": "RFQ-1"},
    )
    assert "quote-1.pdf" in seen(rag, "carol")
    assert "quote-1.pdf" not in seen(rag, "alice") | seen(rag, "bob")


@pytest.mark.parametrize(
    "people", [None, [], "alice", [""], [" alice"], ["a\x1fb"], ["alice", 7], ["x" * 256], ["a"] * 1001]
)
def test_a_document_without_a_usable_list_is_not_added(rag: Rag, people: Any) -> None:
    metadata = {} if people is None else {"allowed_people": people}
    with pytest.raises(ConfigurationError):
        rag.ingest_text("New pump.", document_id="new", source="new", metadata=metadata)
    assert "new" not in seen(rag, "alice", "new pump")


def answering(tmp_path: Path, responses: list[str], **more: Any) -> tuple[Rag, ScriptedGateway]:
    gateway = ScriptedGateway(list(responses))
    settings = config(
        models={"ai": {"model": "openai/a"}}, generation={"enabled": True, "model": "ai"}, **more
    )
    return fill(Rag(Config.model_validate(settings), tmp_path, gateway=gateway)), gateway


def test_no_model_is_paid_for_a_refused_question(tmp_path: Path) -> None:
    rag, gateway = answering(tmp_path, ["It costs 1000 euros [S1]."])
    with pytest.raises(AccessDenied, match="RFQ-2"):
        rag.ask("What does RFQ-2 cost?", scope={"user_id": "alice"})
    assert gateway.aliases == []
    [row] = rag.audit(scope={"user_id": "alice"})
    assert row["status"] == "AccessDenied"
    answer = rag.ask("What does RFQ-1 cost?", scope={"user_id": "alice"})
    assert answer.status == "answered"
    assert "bob" not in json.dumps(answer.sources) and "RFQ-2" not in json.dumps(answer.sources)
    rag.close()


def test_a_follow_up_question_is_checked_when_it_is_complete(tmp_path: Path) -> None:
    sessions = {"enabled": True, "scope_fields": ["user_id"], "rewrite_model": "ai"}
    rag, gateway = answering(
        tmp_path,
        ["It costs 1000 euros [S1].", '{"question": "What does RFQ-2 cost?"}'],
        sessions=sessions,
    )
    alice = {"user_id": "alice"}
    assert rag.ask("What does RFQ-1 cost?", scope=alice, session_id="chat").status == "answered"
    with pytest.raises(AccessDenied, match="RFQ-2"):
        rag.ask("And the second one?", scope=alice, session_id="chat")
    assert gateway.responses == []
    rag.close()


def test_expanding_a_result_keeps_the_check(tmp_path: Path) -> None:
    settings = config(parent_expansion={"enabled": True, "mode": "document"})
    with Rag(Config.model_validate(settings), tmp_path) as rag:
        fill(rag)
        assert seen(rag, "alice") == {"quote-1.pdf", "policy.md"}


def test_settings_that_do_not_work_are_refused() -> None:
    def fails(message: str, **more: Any) -> None:
        with pytest.raises(ValidationError, match=message):
            Config.model_validate(config(**more))

    fails("requires document search", storage={"enabled": False}, retrieval={}, ingestion={})
    fails("must have type list", metadata={"fields": {"allowed_people": {"type": "string"}}})
    fails("requires access.record_field", access={"enabled": True, "record_pattern": "RFQ"})
    fails("must not match an empty", access={**ACCESS, "record_pattern": "x*"})
    fails("not a valid regular", access={**ACCESS, "record_pattern": "("})
    fails("supports only eq and in", metadata={"fields": {"a": {"type": "list", "operators": ["gt"]}}})
    made = Config.model_validate(config())
    assert Config.model_validate(made.model_dump()) == made


def test_without_access_nothing_changes(base_config: dict[str, Any]) -> None:
    fields = Config.model_validate(base_config).metadata.fields
    assert set(fields) == {"tenant", "year"}


def test_the_api_takes_the_person_from_a_header(tmp_path: Path, monkeypatch: Any) -> None:
    pytest.importorskip("fastapi")
    import yaml
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    settings = config(
        api={
            "enabled": True,
            "api_key_env": "TEST_KEY",
            "trusted_scope": {"user_id": "bob"},
            "documents": {"enabled": True},
        }
    )
    path = tmp_path / "rag.yaml"
    path.write_text(yaml.safe_dump(settings))
    monkeypatch.setenv("TEST_KEY", "secret")
    fill(Rag.from_yaml(path)).close()
    key = {"Authorization": "Bearer secret"}
    with TestClient(create_app(path)) as client:

        def ask(headers: Any, question: str = "pump quotation") -> Any:
            return client.post("/retrieve", json={"question": question}, headers=headers)

        # Not the fixed scope of the server: a forgotten header must not act as somebody.
        assert ask(key).status_code == 403
        assert ask([*key.items(), ("X-RAG-User", "alice"), ("X-RAG-User", "bob")]).status_code == 403
        assert ask({**key, "X-RAG-User": "*"}).status_code == 403
        found = ask({**key, "X-RAG-User": "alice"}).json()
        assert {hit["chunk"]["source"] for hit in found} == {"quote-1.pdf", "policy.md"}
        refused = ask({**key, "X-RAG-User": "alice"}, "RFQ-2")
        assert refused.status_code == 403 and "do not have access" in refused.json()["message"]
        source = {"type": "text", "text": "Pump offer for Zoë."}
        document = {"source": source, "document_id": "z", "metadata": {"allowed_people": ["Zoë"]}}
        assert client.post("/documents", json=document, headers=key).status_code == 200
        mine = ask({**key, "X-RAG-User": "Zoë".encode()}, "offer Zoë").json()
        assert "z" in {hit["chunk"]["source"] for hit in mine}


def test_people_come_from_a_database_column(tmp_path: Path, monkeypatch: Any) -> None:
    import sqlite3

    with sqlite3.connect(tmp_path / "rfq.db") as con:
        con.execute("CREATE TABLE rfq (id INTEGER, body TEXT, people TEXT)")
        con.executemany(
            "INSERT INTO rfq VALUES (?,?,?)", [(1, "pump one", '["alice"]'), (2, "pump two", '["bob"]')]
        )
    monkeypatch.setenv("RFQ_DB", f"sqlite:///{tmp_path / 'rfq.db'}")
    job = {
        "tool": "all",
        "id_column": "id",
        "text_columns": ["body"],
        "metadata_columns": {"allowed_people": "people"},
    }
    settings = config(
        live_data={
            "enabled": True,
            "sources": {"db": {"dialect": "sqlite", "connection_env": "RFQ_DB"}},
            "tools": {"all": {"source": "db", "description": "RFQs", "sql": "SELECT * FROM rfq"}},
        },
        db_ingestion={"enabled": True, "jobs": {"rfq": job}},
    )
    with Rag(Config.model_validate(settings), tmp_path) as rag:
        rag.initialize()
        assert rag.sync_database("rfq")["upserted"] == 2
        [hit] = rag.retrieve("pump", scope={"user_id": "alice"})
        assert "one" in hit.chunk.text
        with sqlite3.connect(tmp_path / "rfq.db") as con:
            con.execute("UPDATE rfq SET people = 'alice, bob'")  # not a list: a comma can be part of a name
        with pytest.raises(ConfigurationError, match="JSON array"):
            rag.sync_database("rfq")
