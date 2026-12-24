from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from configurable_rag import Config, Rag
from configurable_rag.api import create_app
from configurable_rag.errors import AccessDenied, ConfigurationError


def test_live_query_scope_and_row_limit(tmp_path: Path, monkeypatch) -> None:
    db = tmp_path / "live.db"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE production (tenant TEXT, value INTEGER)")
        con.executemany("INSERT INTO production VALUES (?,?)", [("A", 10), ("A", 20), ("B", 99)])
    (tmp_path / "get.sql").write_text("SELECT value FROM production WHERE tenant=:tenant ORDER BY value")
    monkeypatch.setenv("LIVE_DB", "sqlite:///" + str(db))
    config = Config.model_validate(
        {
            "live_data": {
                "enabled": True,
                "sources": {"operations": {"dialect": "sqlite", "connection_env": "LIVE_DB"}},
                "tools": {
                    "get": {
                        "source": "operations",
                        "description": "production",
                        "query_file": "get.sql",
                        "max_rows": 1,
                        "parameters": {"tenant": {"type": "string", "source": "scope"}},
                    }
                },
            }
        }
    )
    with Rag(config, tmp_path) as rag:
        result = rag.query_tool("get", {}, scope={"tenant": "A"})
        assert result["rows"] == [{"value": 10}] and result["truncated"]
        assert "fetched_at" in result
        with pytest.raises(ConfigurationError):
            rag.query_tool("get", {"tenant": "B"}, scope={"tenant": "A"})
        with pytest.raises(AccessDenied):
            rag.query_tool("get", {})
        with pytest.raises(AccessDenied):
            rag.query_tool("other", {})


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM records",
        "SELECT 1; DROP TABLE x",
        "SELECT 1 -- comment",
        "SELECT * INTO OUTFILE '/tmp/x' FROM t",
    ],
)
def test_unsafe_template_rejected(query: str) -> None:
    from configurable_rag.live import validate_query

    with pytest.raises(ConfigurationError):
        validate_query(query)


def test_api_auth_scope_and_disabled_routes(corpus: Rag, tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    data = corpus.config.model_dump()
    data["api"] = {"enabled": True, "api_key_env": "RAG_API_KEY", "trusted_scope": {"tenant": "A"}}
    config_file = tmp_path / "api.yaml"
    config_file.write_text(json.dumps(data))
    monkeypatch.setenv("RAG_API_KEY", "test-only-key")
    app = create_app(config_file)
    with TestClient(app) as client:
        assert client.get("/health").status_code in (401, 403)
        headers = {"Authorization": "Bearer test-only-key"}
        assert client.get("/health", headers=headers).status_code == 200
        assert client.post("/ask", json={"question": "leave"}, headers=headers).status_code == 404
        response = client.post("/retrieve", json={"question": "leave"}, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()[0]["chunk"]["metadata"]["tenant"] == "A"
        assert (
            client.post(
                "/retrieve", json={"question": "leave", "scope": {"tenant": "B"}}, headers=headers
            ).status_code
            == 422
        )
