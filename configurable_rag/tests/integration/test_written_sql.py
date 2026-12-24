"""AI-written SQL on real servers, with the queries a model is likely to write."""

from __future__ import annotations

import datetime
import uuid
from pathlib import Path

import pytest
from conftest import ScriptedGateway

from configurable_rag import Config, Rag
from configurable_rag.check import check
from configurable_rag.errors import IntegrationError
from configurable_rag.models import Budget

from .conftest import require_env

SHARED = [
    ("SELECT SUM(pieces) AS item FROM {t}", [{"item": "15"}]),
    (
        "WITH a AS (SELECT item, pieces FROM {t}) SELECT item FROM a WHERE pieces = (SELECT MAX(pieces) FROM a)",
        ["bolt"],
    ),
    (
        "SELECT x.item FROM {t} AS x JOIN {t} AS y ON x.item = y.item ORDER BY x.item LIMIT 1",
        ["100% 'nut': \"a\""],
    ),
    ("SELECT item FROM {t} WHERE item LIKE '100% ''nut'': %'", ["100% 'nut': \"a\""]),
    ("SELECT item, ROW_NUMBER() OVER (ORDER BY pieces DESC) AS n FROM {t}", None),
    (
        "SELECT CASE WHEN COUNT(*) > 1 THEN 'many' ELSE 'few' END AS item FROM {t} UNION SELECT 'many'",
        ["many"],
    ),
]
OWN = {
    "postgresql": [
        "SELECT TO_CHAR(DATE_TRUNC('month', d), 'YYYY-MM') AS item FROM {t} GROUP BY TO_CHAR(DATE_TRUNC('month', d), 'YYYY-MM')",
        "SELECT DISTINCT EXTRACT(YEAR FROM d)::int::text || '-12' AS item FROM {t} WHERE d > CURRENT_DATE - INTERVAL '1000 years'",
    ],
    "mysql": [
        "SELECT DATE_FORMAT(d, '%Y-%m') AS item FROM {t} GROUP BY DATE_FORMAT(d, '%Y-%m')",
        "SELECT DISTINCT CONCAT(YEAR(d), '-', MONTH(d)) AS item FROM {t} WHERE d > DATE_SUB(CURDATE(), INTERVAL 900 YEAR)",
    ],
}


@pytest.mark.parametrize("dialect", ["postgresql", "mysql", "mariadb"])
def test_written_sql(dialect: str, tmp_path: Path) -> None:
    import sqlalchemy as sa

    variable = {
        "postgresql": "RAG_TEST_POSTGRES_URL",
        "mysql": "RAG_TEST_MYSQL_URL",
        "mariadb": "RAG_TEST_MARIADB_URL",
    }[dialect]
    url, table = require_env(variable), "it_" + uuid.uuid4().hex[:12]
    family = "postgresql" if dialect == "postgresql" else "mysql"
    driver = "postgresql+psycopg" if family == "postgresql" else "mysql+pymysql"
    engine = sa.create_engine(sa.engine.make_url(url).set(drivername=driver))
    day = datetime.date(2026, 12, 1)
    rows = [
        ("A", 1, "bolt", 10),
        ("A", 1, "100% 'nut': \"a\"", 5),
        ("a", 2, "wrong", 100),
        ("B", 2, "wrong", 100),
    ]
    readable = {
        "columns": {"item": "", "pieces": "", "d": ""},
        "scope": {"tenant": "tenant", "number": "number"},
    }
    settings = {
        "models": {"ai": {"model": "openai/a"}},
        "generation": {"enabled": True, "model": "ai"},
        "live_data": {
            "enabled": True,
            "mode": "ai",
            "auto_route": True,
            "router_model": "ai",
            "sources": {"db": {"dialect": family, "connection_env": variable}},
            "written": {"model": "ai", "max_rows": 5, "tables": {"db": {table: readable}}},
        },
    }  # fmt: skip
    scope = {"tenant": "A", "number": 1}
    try:
        with engine.begin() as con:
            con.exec_driver_sql(
                f"CREATE TABLE {table} (tenant VARCHAR(9), number INT, item VARCHAR(40), pieces INT, d DATE)"
            )
            con.execute(
                sa.text(f"INSERT INTO {table} VALUES (:t, :n, :i, :p, :d)"),
                [{"t": t, "n": n, "i": i, "p": p, "d": day} for t, n, i, p in rows],
            )
        with Rag(Config.model_validate(settings), tmp_path, gateway=ScriptedGateway([])) as rag:

            def ask(sql: str, **trusted: object) -> list[dict]:
                rag.gateway.responses[:] = [__import__("json").dumps({"sql": sql.replace("{t}", table)})]
                return rag.try_sql("question", scope={**scope, **trusted})["rows"]

            for sql, expected in SHARED:
                found = ask(sql)
                if expected is None:
                    assert len(found) == 2
                else:
                    assert [{"item": str(row["item"])} for row in found] == [
                        x if isinstance(x, dict) else {"item": x} for x in expected
                    ], sql
            for sql in OWN[family]:
                assert ask(sql) == [{"item": "2026-12"}], sql
            assert ask("SELECT item FROM {t}", tenant="a", number=2) == [{"item": "wrong"}]
            assert ask("SELECT item FROM {t}", tenant="a") == []
            if family == "mysql":  # there, 0 equals every word
                assert ask("SELECT item FROM {t}", tenant=0) == []
            # The database's own message reaches the model.
            rag.gateway.responses[:] = ['{"sql": "SELECT x.item FROM %s"}' % table, '{"sql": null}']
            assert rag.try_sql("question", scope=scope)["sql"] is None
            with pytest.raises(IntegrationError):
                rag.live.execute_written(
                    "db", f"SELECT tenant FROM {table}", scope, Budget.from_config(rag.config)
                )
            assert table in rag.live.readable_tables("db")
            row = {"part": "Tables the AI may read (db)", "ok": True, "message": "1 found"}
            assert row in check(rag.config, tmp_path, models=False)
            readable["columns"]["itme"] = ""
            rows = check(Config.model_validate(settings), tmp_path, models=False)
            assert any(not row["ok"] and "itme" in row["message"] for row in rows)
    finally:
        with engine.begin() as con:
            con.exec_driver_sql(f"DROP TABLE IF EXISTS {table}")
        engine.dispose()
