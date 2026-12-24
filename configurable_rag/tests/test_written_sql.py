"""SQL that the AI writes: which tables, columns, rows and functions it can reach, and the three modes."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from test_context_files import Listening

from configurable_rag import Config, Rag
from configurable_rag.check import check as check_connections
from configurable_rag.config import ReadableTable
from configurable_rag.errors import AccessDenied, FeatureDisabled, IntegrationError
from configurable_rag.intelligence import offered_tools
from configurable_rag.written_sql import Refused, secure

STOCK = {"description": "Pieces in the shop", "columns": {"item": "Name", "pieces": "How many"}}
TABLES = {
    "stock": ReadableTable.model_validate({**STOCK, "scope": {"tenant": "tenant"}}),
    "sales.orders": ReadableTable.model_validate({"columns": {"id": "", "item": "", "ordered_on": ""}}),
}


def check(sql: str, dialect: str = "postgresql", rows: int = 10) -> str:
    return secure(sql, TABLES, dialect, {"tenant": "A"}, rows)[0]


def test_a_table_becomes_its_readable_columns_and_rows() -> None:
    text, values = secure("SELECT s.pieces FROM Stock s", TABLES, "postgresql", {"tenant": "A"}, 10)
    assert text == (
        'SELECT s.pieces FROM (SELECT "item", "pieces" FROM "stock" WHERE "tenant" = :rag_scope_0_) AS s LIMIT 11'
    )
    assert values == {"rag_scope_0_": "A"}
    assert "CAST(`tenant` AS BINARY) = CAST(:rag_scope_0_ AS BINARY)" in check(
        "SELECT item FROM stock", "mysql"
    )
    text = check("SELECT sales.orders.id FROM sales.orders")
    assert (
        text
        == 'SELECT orders.id FROM (SELECT "id", "item", "ordered_on" FROM "sales"."orders") AS orders LIMIT 11'
    )
    for scope in ({}, {"tenant": None}, {"tenant": ["A"]}, {"tenant": True}):
        with pytest.raises(AccessDenied):
            secure("SELECT item FROM stock", TABLES, "sqlite", scope, 10)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT item, SUM(pieces) AS total FROM stock WHERE item LIKE 'b%' GROUP BY item HAVING SUM(pieces) > 1 "
        "ORDER BY total DESC NULLS LAST LIMIT 5",
        "WITH a AS (SELECT * FROM stock), b AS (SELECT item FROM a) SELECT COUNT(DISTINCT b.item) FROM b JOIN a "
        "ON a.item = b.item",
        "SELECT item, ROW_NUMBER() OVER (PARTITION BY item ORDER BY pieces) AS n FROM stock",
        "SELECT CASE WHEN pieces = 0 THEN 'no' ELSE 'yes' END AS there FROM stock UNION ALL SELECT 'x'",
        "SELECT COALESCE(ROUND(AVG(pieces), 2), 0) FROM stock WHERE item IN (SELECT item FROM sales.orders)",
        "SELECT DATE_TRUNC('month', ordered_on), EXTRACT(YEAR FROM ordered_on) FROM sales.orders "
        "WHERE ordered_on >= CURRENT_DATE - INTERVAL '7 days' AND ordered_on::date < DATE '2026-12-24'",
        "SELECT STRING_AGG(item, ', ' ORDER BY item) FILTER (WHERE pieces > 1) FROM stock",
    ],
)
def test_ordinary_questions_are_possible(sql: str) -> None:
    assert check(sql).count("LIMIT") == 1


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM stock",
        "SELECT 1; DROP TABLE stock",
        "WITH x AS (DELETE FROM stock RETURNING item) SELECT * FROM x",
        "SELECT item INTO copy FROM stock",
        "SELECT item FROM stock FOR UPDATE",
        "SELECT * FROM staff",
        "SELECT * FROM other.stock",
        "SELECT * FROM pg_catalog.pg_user",
        "SELECT * FROM information_schema.tables",
        "SELECT (SELECT password FROM staff) FROM stock",
        "SELECT item FROM stock UNION SELECT name FROM staff",
        "SELECT item FROM stock WHERE EXISTS (SELECT 1 FROM staff)",
        "SELECT tenant FROM stock",
        "SELECT stock.tenant FROM stock",
        "SELECT ctid FROM stock",
        "SELECT pg_sleep(10)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT query_to_xml('select * from staff', true, true, '')",
        "SELECT * FROM pg_ls_dir('.')",
        "SELECT * FROM generate_series(1, 1000000000) AS item",
        "SELECT REPEAT(item, 1000000000) FROM stock",
        "SELECT version(), current_user FROM stock",
        "SELECT 'staff'::regclass",
        "SELECT (stock).item FROM stock",
        "SELECT :tenant",
        "SELECT ':rag_scope_0_' FROM stock",
        "SELECT 'a\\' OR 1=1' FROM stock",
        "SELECT $$x$$",
        "TABLE staff",
        "VALUES (1)",
        "EXPLAIN SELECT item FROM stock",
        "SELECT * FROM stock, LATERAL (SELECT * FROM staff) x",
        "SELECT * FROM ONLY stock TABLESAMPLE SYSTEM (1)",
        # A name after WITH must not hide that a table outside its reach is meant.
        "WITH a AS (SELECT * FROM staff), staff AS (SELECT 1 AS x) SELECT * FROM a",
        "WITH staff AS (SELECT * FROM staff) SELECT * FROM staff",
        "SELECT * FROM staff, (WITH staff AS (SELECT 1 AS x) SELECT * FROM staff) y",
        "WITH stock AS (SELECT 1 AS tenant) SELECT * FROM stock",
        "WITH RECURSIVE a AS (SELECT 1 AS n UNION ALL SELECT n FROM a) SELECT * FROM a",
        "",
        "not sql at all",
        "SELECT " + "(" * 5000 + "1" + ")" * 5000,
    ],
)
def test_everything_else_is_refused(sql: str) -> None:
    with pytest.raises(Refused):
        check(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT SLEEP(5)",
        "SELECT BENCHMARK(1, 1)",
        "SELECT LOAD_FILE('/etc/passwd')",
        "SELECT @@version",
        "SELECT @a := 1",
        "SELECT DATABASE()",
        "SELECT item FROM stock INTO OUTFILE '/tmp/x'",
    ],
)
def test_mysql_has_its_own_dangers(sql: str) -> None:
    with pytest.raises(Refused):
        check(sql, "mysql")


def test_text_stays_text() -> None:
    # MySQL would run what is in this kind of comment.
    assert "staff" not in check("SELECT item FROM stock /*! UNION SELECT name FROM staff */", "mysql")
    assert "'it''s \\:tenant 10\\:30'" in check("SELECT 'it''s :tenant 10:30' FROM stock")
    # The definition decides the spelling: PostgreSQL would take "STAFF" for another table.
    text = check('WITH staff AS (SELECT 1 AS x) SELECT x FROM "STAFF"')
    assert 'FROM staff AS "STAFF"' in text
    many = {f"c{number}": f"f{number}" for number in range(12)}
    table = ReadableTable.model_validate({"columns": {"x": ""}, "scope": many})
    text, values = secure("SELECT x FROM t", {"t": table}, "sqlite", {f"f{n}": n for n in range(12)}, 5)
    assert all(f'"c{n}" = :rag_scope_{n}_' in text and values[f"rag_scope_{n}_"] == n for n in range(12))


def test_the_row_limit_always_applies() -> None:
    assert check("SELECT item FROM stock LIMIT 3").endswith("LIMIT 3")
    for given in ("LIMIT 500", "LIMIT 5 + 500", "FETCH FIRST 500 ROWS ONLY", ""):
        assert check(f"SELECT item FROM stock {given}").endswith("LIMIT 11")


# The modes


def shop(base: Path, monkeypatch: pytest.MonkeyPatch, mode: str, **more: Any) -> dict[str, Any]:
    with sqlite3.connect(base / "shop.db") as con:
        con.execute("CREATE TABLE stock (tenant TEXT, item TEXT, pieces INTEGER, secret TEXT)")
        rows = [("A", "bolt", 7, "s"), ("A", "nut", 5, "s"), ("B", "bolt", 900, "s")]
        con.executemany("INSERT INTO stock VALUES (?, ?, ?, ?)", rows)
    monkeypatch.setenv("SHOP", f"sqlite:///{base / 'shop.db'}")
    tool = {
        "source": "shop",
        "description": "Stock of an item",
        "sql": "SELECT pieces FROM stock WHERE item = :item AND tenant = 'A'",
        "parameters": {"item": {"type": "string"}},
    }
    written = {
        "model": "writer",
        "rules": "Pieces are single units.",
        "tables": {"shop": {"stock": {**STOCK, "scope": {"tenant": "tenant"}}}},
    }
    live = {
        "enabled": True,
        "mode": mode,
        "sources": {"shop": {"dialect": "sqlite", "connection_env": "SHOP"}},
        "tools": {"stock": tool},
        "written": written if mode != "approved" else {},
        "auto_route": True,
        "router_model": "ai",
    }
    return {
        "models": {"ai": {"model": "openai/a"}, "writer": {"model": "openai/w"}},
        "generation": {"enabled": True, "model": "ai"},
        "live_data": {**live, **more.pop("live", {})},
        **more,
    }


def make(base: Path, settings: dict[str, Any], *answers: str) -> Rag:
    return Rag(Config.model_validate(settings), base, gateway=Listening(list(answers)))


def route(name: str, **parameters: str) -> str:
    return json.dumps({"use_documents": False, "tools": [{"name": name, "parameters": parameters}]})


ASK = route("write_sql", database="shop", request="Total pieces")
GOOD = '{"sql": "SELECT SUM(pieces) AS total FROM stock"}'
MINE = {"tenant": "A"}


def test_each_mode_offers_only_its_queries(tmp_path: Path, monkeypatch: Any) -> None:
    offered = {}
    for mode in ("approved", "ai", "both"):
        base = tmp_path / mode
        base.mkdir()
        settings = shop(base, monkeypatch, mode)
        offered[mode] = offered_tools(Config.model_validate(settings))
        if mode != "approved":
            continue
        with make(base, settings, ASK, "x") as rag:
            assert rag.ask("Total?", scope=MINE).status == "source_unavailable"
            assert rag.gateway.aliases == ["ai"]  # nothing was written
            with pytest.raises(FeatureDisabled):
                rag.try_sql("Total?")
    assert list(offered["approved"]) == ["stock"] and list(offered["ai"]) == ["write_sql"]
    assert list(offered["both"]) == ["stock", "write_sql"]
    assert "Only when no other listed tool" in offered["both"]["write_sql"]["description"]


def test_ai_written_query_answers_with_the_rows_of_the_person(tmp_path: Path, monkeypatch: Any) -> None:
    with make(tmp_path, shop(tmp_path, monkeypatch, "ai"), ASK, GOOD, "12 pieces [S1].") as rag:
        answer = rag.ask("How many pieces do we have?", scope=MINE)
        assert answer.status == "answered" and rag.gateway.aliases == ["ai", "writer", "ai"]
        found = json.loads(answer.sources[0]["text"])
        assert found["rows"] == [{"total": 12}] and found["sql"].startswith("SELECT SUM")
        system, user = (message["content"] for message in rag.gateway.seen[1])
        assert "Pieces are single units." in system and "for sqlite 3" in system
        assert json.loads(user)["tables"] == {"stock": STOCK} and "secret" not in user
        assert any(event.get("sql") for event in rag.audit(scope=MINE, limit=1)[0]["trace"])
        # Without the trusted value there is no query at all.
        rag.gateway.responses += [ASK, GOOD]
        with pytest.raises(AccessDenied):
            rag.ask("How many?")
        with pytest.raises(AccessDenied, match="Approved queries are off"):
            rag.query_tool("stock", {"item": "bolt"})


def test_both_uses_the_approved_query_when_it_fits(tmp_path: Path, monkeypatch: Any) -> None:
    settings = shop(tmp_path, monkeypatch, "both")
    with make(tmp_path, settings, route("stock", item="bolt"), "7 [S1].", ASK, GOOD, "12 [S1].") as rag:
        assert json.loads(rag.ask("Bolts?", scope=MINE).sources[0]["text"])["rows"] == [{"pieces": 7}]
        assert json.loads(rag.ask("All?", scope=MINE).sources[0]["text"])["rows"] == [{"total": 12}]


def test_a_query_that_fails_is_corrected_once(tmp_path: Path, monkeypatch: Any) -> None:
    settings = shop(tmp_path, monkeypatch, "ai")
    secret, wrong = '{"sql": "SELECT secret FROM stock"}', '{"sql": "SELECT x.item FROM stock"}'
    for bad, reason in ((secret, "no readable column secret"), (wrong, "refused the query"), ("oh", "JSON")):
        with make(tmp_path, settings, ASK, bad, GOOD, "12 [S1].") as rag:
            assert rag.ask("Total?", scope=MINE).status == "answered"
            assert reason in rag.gateway.seen[2][-1]["content"]
    with make(tmp_path, settings, ASK, secret, secret) as rag:
        assert rag.ask("Total?", scope=MINE).status == "source_unavailable"


def test_tables_that_cannot_answer_give_no_answer(tmp_path: Path, monkeypatch: Any) -> None:
    with make(tmp_path, shop(tmp_path, monkeypatch, "ai"), ASK, '{"sql": null}') as rag:
        assert rag.ask("Weather?", scope=MINE).status == "insufficient_evidence"


def test_planning_can_ask_for_a_written_query(tmp_path: Path, monkeypatch: Any) -> None:
    settings = shop(
        tmp_path, monkeypatch, "both", live={"auto_route": False}, planning={"enabled": True, "model": "ai"}
    )
    tools = json.loads(ASK)["tools"]
    plan = json.dumps({"requirements": ["total"], "queries": [], "tools": tools})
    with make(tmp_path, settings, plan, GOOD, "12 [S1].") as rag:
        assert rag.ask("Total?", scope=MINE).status == "answered"
        rag.gateway.responses.append(plan.replace('"shop"', '"other"'))
        assert rag.ask("Total?", scope=MINE).status == "invalid_plan"


def test_a_query_can_be_tried(tmp_path: Path, monkeypatch: Any) -> None:
    with make(tmp_path, shop(tmp_path, monkeypatch, "ai"), GOOD, '{"sql": null}') as rag:
        assert rag.try_sql("Total?", scope=MINE)["rows"] == [{"total": 12}]
        assert rag.try_sql("Weather?", scope=MINE)["sql"] is None
        with pytest.raises(IntegrationError):
            rag.live.execute_written("shop", "SELECT secret FROM stock", MINE, None)
        assert set(rag.live.readable_tables("shop")["stock"]["columns"]) == {
            "tenant",
            "item",
            "pieces",
            "secret",
        }


@pytest.mark.parametrize(
    ("live", "problem"),
    [
        ({"written": {"model": "writer"}}, "written.tables"),
        ({"auto_route": False}, "auto_route or planning"),
        ({"written": {"model": "none", "tables": {"shop": {"stock": STOCK}}}}, "Undefined model"),
        ({"written": {"model": "writer", "tables": {"x": {"stock": STOCK}}}}, "undefined source"),
        ({"written": {"model": "writer", "tables": {"shop": {"a; b": STOCK}}}}, "schema.table"),
        ({"tools": {"write_sql": {"source": "shop", "description": "x", "sql": "SELECT 1"}}}, "reserved"),
        ({"tools": {"x": {"source": "shop", "description": "x"}}}, "sql or query_file"),
    ],
)
def test_incomplete_settings_are_named(live: Any, problem: str, tmp_path: Path, monkeypatch: Any) -> None:
    with pytest.raises(ValueError, match=problem):
        Config.model_validate(shop(tmp_path, monkeypatch, "ai", live=live))


def test_check_finds_a_wrong_table(tmp_path: Path, monkeypatch: Any) -> None:
    settings = shop(tmp_path, monkeypatch, "ai")
    for table, fine in (("stock", True), ("stok", False)):
        settings["live_data"]["written"]["tables"]["shop"] = {table: STOCK}
        rows = check_connections(Config.model_validate(settings), tmp_path, models=False)
        found = next(row for row in rows if row["part"] == "Tables the AI may read (shop)")
        assert found["ok"] == fine and ("stok" in found["message"]) != fine
