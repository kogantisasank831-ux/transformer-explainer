"""What is particular to document search in MariaDB."""

from __future__ import annotations

import random
import string
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Iterator

import pytest

from configurable_rag import Condition, Config, Group
from configurable_rag.adapters import mariadb
from configurable_rag.adapters.mariadb import MariaDBStore
from configurable_rag.errors import ConfigurationError
from configurable_rag.types import Chunk

from .conftest import require_env

pytestmark = pytest.mark.integration
URL = "RAG_TEST_MARIADB_SEARCH_URL"
FIELDS = {
    "tenant": {"type": "string", "required": True},
    "year": {"type": "integer", "operators": ["eq", "in", "gte"]},
    "price": {"type": "number", "operators": ["eq", "lt"]},
    "public": {"type": "boolean"},
    "date": {"type": "date", "operators": ["eq", "gte"]},
}


def config(variable: str = URL, **storage: Any) -> Config:
    return Config.model_validate(
        {
            "models": {"embed": {"model": "openai/test-vector"}},
            "storage": {"enabled": True, "backend": "mariadb", "connection_env": variable, **storage},
            "embeddings": {"enabled": True, "model": "embed", "dimensions": 2},
            "metadata": {"fields": FIELDS, "scope_fields": ["tenant"]},
        }
    )


def chunk(name: str, text: str = "annual leave", vector: tuple[float, ...] = (1, 0), **values: Any) -> Chunk:
    return Chunk(name, name, text, "s", {"tenant": "a", **values}, vector=vector, version="1")


@pytest.fixture
def store() -> Iterator[MariaDBStore]:
    require_env(URL)
    made = MariaDBStore(config(), "it_" + uuid.uuid4().hex[:12])
    made.initialize()
    yield made
    with made.engine.begin() as con:
        con.exec_driver_sql(f"DROP TABLE {made.name}")
    made.close()


def ids(hits: list[Any]) -> list[str]:
    return [hit.chunk.id for hit in hits]


def test_names_that_look_alike_are_different_tenants(store: MariaDBStore) -> None:
    names = ["a", "A", "a ", "ä", "", "a" * 300, "a" * 299 + "b"]
    for number, tenant in enumerate(names):
        store.replace("doc", [chunk(str(number), tenant=tenant)], Condition(field="tenant", value=tenant))
    for number, tenant in enumerate(names):
        only = Condition(field="tenant", value=tenant)
        for strategy in ("keyword", "vector", "hybrid"):
            assert ids(store.search("leave", [1, 0], only, strategy, 10)) == [str(number)]
    store.replace("0", [], Condition(field="tenant", value="A"))
    assert ids(store.search("leave", [1, 0], Condition(field="tenant", value="a"), "vector", 10)) == ["0"]


def test_every_field_type_can_be_filtered(store: MariaDBStore) -> None:
    store.replace("1", [chunk("1", year=2026, price=9.5, public=True, date="2026-01-31")], None)
    store.replace("2", [chunk("2", year=2025, price=20, public=False, date="2025-12-31")], None)
    store.replace("3", [chunk("3")], None)  # no values: matches no condition

    def found(field: str, op: str, value: Any) -> list[str]:
        return ids(store.search("", [1, 0], Condition(field=field, op=op, value=value), "vector", 10))

    assert found("year", "gte", 2026) == ["1"] and found("year", "in", [2025, 2026]) == ["1", "2"]
    assert found("price", "eq", 9.5) == ["1"] and found("price", "lt", 100) == ["1", "2"]
    assert found("public", "eq", True) == ["1"] and found("public", "eq", False) == ["2"]
    assert found("date", "gte", "2026-01-01") == ["1"]
    either = Group(
        op="or", conditions=[Condition(field="year", value=2025), Condition(field="price", value=9.5)]
    )
    assert ids(store.search("", [1, 0], either, "vector", 10)) == ["1", "2"]


def test_text_comes_back_unchanged_and_odd_questions_do_not_fail(
    store: MariaDBStore, monkeypatch: Any
) -> None:
    text = "Ünïcode 😀 'quotes' \\ back\\slash % :name \x00 日本 Who is it?"
    store.replace("1", [chunk("1", text)], None)
    assert store.fetch_document("1", "1", None, 5)[0].text == text
    assert store.fetch_document("1", "2", None, 5) == []
    for question in ("UNICODE", "who", "'quotes'", "Who* is it?", "-quotes"):
        assert ids(store.search(question, [], None, "keyword", 5)) == ["1"], question
    for question in ('+"-(', "*", "", "%s :x", "@@@ ~~", "'; DROP TABLE x; --", "<>()", '"unclosed', "😀"):
        store.search(question, [], None, "keyword", 5)
    pick = random.Random(1)
    for _ in range(300):
        question = "".join(pick.choices(string.punctuation + "ab \x00\n", k=pick.randint(1, 8)))
        store.search(question, [], None, "keyword", 5)
    # A vector of zeros has no direction and is never the nearest.
    store.replace("2", [chunk("2", vector=(0, 0))], None)
    assert ids(store.search("", [1, 0], None, "vector", 5)) == ["1"]
    assert store.search("", [0, 0], None, "vector", 5) == []
    store.replace("3", [chunk(str(n), vector=(1, n)) for n in range(3, 40)], None)
    monkeypatch.setattr(mariadb, "EXACT_ROWS", 0)
    assert ids(store.search("", [1, 0], None, "vector", 3)) == ["1", "3", "4"]


def test_documents_can_be_added_at_the_same_time(store: MariaDBStore) -> None:
    def write(number: int) -> None:
        name = f"doc{number % 5}"
        store.replace(
            name,
            [Chunk(f"{name}:{i}", name, "leave", "s", {"tenant": "a"}, vector=(1, i)) for i in range(20)],
            None,
        )

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(write, range(60)))
    assert len(store.search("leave", [], None, "keyword", 1000)) == 100
    assert len(store.search("", [1, 0], None, "vector", 1000)) == 100


def test_a_failed_change_keeps_the_old_document(store: MariaDBStore) -> None:
    store.replace("1", [chunk("1")], None)
    with pytest.raises(Exception):
        store.replace("1", [chunk("1", "new"), chunk("2", vector=(1, 2, 3))], None)
    assert store.fetch_document("1", "1", None, 5)[0].text == "annual leave"


@pytest.mark.parametrize(
    "variable, message",
    [
        ("RAG_TEST_MARIADB_URL", "11.8 or later; this server is 11.4"),
        ("RAG_TEST_MYSQL_URL", "server is MySQL"),
    ],
)
def test_an_unsuitable_server_is_refused(variable: str, message: str) -> None:
    require_env(variable)
    store = MariaDBStore(config(variable), "it_x")
    with pytest.raises(ConfigurationError, match=message):
        store.initialize()
    store.close()


def test_an_index_with_too_little_memory_is_not_used(store: MariaDBStore, monkeypatch: Any) -> None:
    with store.engine.connect() as con:
        assert store._fits(con)
        monkeypatch.setattr(MariaDBStore, "_index_bytes", 1 << 50)
        store.replace("1", [chunk(str(n)) for n in range(50)], None)
        con.exec_driver_sql(f"ANALYZE TABLE {store.name}")
        assert not store._fits(con)
    assert "compares every passage" in (store.ping() or "")
