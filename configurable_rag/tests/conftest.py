from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa

from configurable_rag import Config, Rag
from configurable_rag.models import Budget
from configurable_rag.tracking import TrackingStore
from configurable_rag.types import CallResult


@pytest.fixture(autouse=True)
def tracking_database(request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: Any) -> Path | None:
    """Stand in for the required PostgreSQL. tests/integration/test_tracking.py covers the real one."""
    if request.module.__name__.endswith("test_tracking"):
        return None
    path = tmp_path / "tracking.db"

    def create(config: Config) -> TrackingStore:
        return TrackingStore(sa.create_engine(f"sqlite:///{path}"), config.tracking)

    monkeypatch.setattr("configurable_rag.pipeline.create_tracking", create)
    monkeypatch.setattr("configurable_rag.api.create_tracking", create)
    return path


@pytest.fixture
def base_config() -> dict[str, Any]:
    return {
        "storage": {"enabled": True, "path": "corpus.db"},
        "ingestion": {"enabled": True, "chunking": {"size": 120, "overlap": 10}},
        "retrieval": {"enabled": True},
        "metadata": {
            "fields": {
                "tenant": {"type": "string", "required": True},
                "year": {"type": "integer", "operators": ["eq", "gte", "in"]},
            },
            "scope_fields": ["tenant"],
        },
    }


@pytest.fixture
def corpus(tmp_path: Path, base_config: dict[str, Any]) -> Rag:
    rag = Rag(Config.model_validate(base_config), tmp_path)
    rag.initialize()
    path = tmp_path / "policy.txt"
    path.write_text("Employees receive 20 days annual leave. Leave requires manager approval.")
    rag.ingest(path, metadata={"year": 2026}, scope={"tenant": "A"}, document_id="policy")
    path.write_text("Employees receive 99 days annual leave. This belongs to another tenant.")
    rag.ingest(path, metadata={"year": 2025}, scope={"tenant": "B"}, document_id="policy")
    yield rag
    rag.close()


@dataclass
class ScriptedGateway:
    responses: list[str | Exception]
    aliases: list[str] = field(default_factory=list)

    def call(self, alias: str, messages: list[dict[str, str]], budget: Budget) -> CallResult:
        budget.consume(alias, "test_completion")
        self.aliases.append(alias)
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return CallResult(response, alias)

    def embed(self, alias: str, texts: list[str], budget: Budget) -> list[list[float]]:
        budget.consume(alias, "test_embedding")
        return [[1.0, 0.0] for _ in texts]

    def close(self) -> None:
        pass


def evaluation(answer: str, supported: bool = True, addressed: bool = True) -> str:
    return json.dumps(
        {
            "claims": [{"claim": answer, "supported": supported, "sources": ["S1"]}],
            "requirements": [{"requirement": "leave allowance", "addressed": addressed}],
            "reasons": [],
        }
    )
