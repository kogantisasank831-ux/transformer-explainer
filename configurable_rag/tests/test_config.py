from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from configurable_rag import Config, Rag, load_config
from configurable_rag.errors import ConfigurationError, FeatureDisabled


def test_everything_absent_is_off() -> None:
    cfg = Config()
    assert not any(v.get("enabled", False) for v in cfg.model_dump().values() if isinstance(v, dict))
    rag = Rag(cfg)
    for op in [
        lambda: rag.initialize(),
        lambda: rag.retrieve("hello"),
        lambda: rag.ask("hello"),
        lambda: rag.ingest("missing.txt"),
        lambda: rag.query_tool("x", {}),
    ]:
        with pytest.raises(FeatureDisabled):
            op()
    assert rag._store is None and rag._gateway is None and rag._live is None


@pytest.mark.parametrize(
    "data",
    [
        {"typo": True},
        {"retrieval": {"enabled": True}},
        {"escalation": {"enabled": True}},
        {"confidence": {"enabled": True}},
        {"api": {"enabled": True}},
        {"storage": {"namespace": "x;DROP TABLE y"}},
        {"ingestion": {"chunking": {"size": 20, "overlap": 20}}},
        {"generation": {"enabled": "true"}},
        {"retrieval": {"min_rerank_score": 0.3}},
    ],
)
def test_invalid_combinations_fail(data: dict) -> None:
    with pytest.raises(ValidationError):
        Config.model_validate(data)


def test_disabled_bad_endpoint_not_loaded(tmp_path: Path) -> None:
    cfg = Config.model_validate(
        {"storage": {"enabled": False, "backend": "qdrant"}, "live_data": {"enabled": False}}
    )
    rag = Rag(cfg, tmp_path)
    assert rag._store is None


def test_duplicate_yaml_keys_rejected(tmp_path: Path) -> None:
    file = tmp_path / "rag.yaml"
    file.write_text("generation:\n  enabled: false\n  enabled: true\n")
    with pytest.raises(ConfigurationError, match="unique"):
        load_config(file)


def test_yaml_python_tags_rejected(tmp_path: Path) -> None:
    file = tmp_path / "rag.yaml"
    file.write_text("x: !!python/object/apply:os.system ['echo BAD']")
    with pytest.raises(ConfigurationError):
        load_config(file)


def test_disabled_tools_file_not_read(tmp_path: Path) -> None:
    file = tmp_path / "rag.yaml"
    file.write_text("tools_file: missing.yaml\nlive_data:\n  enabled: false\n")
    assert not load_config(file).live_data.enabled


def test_import_does_not_import_integrations() -> None:
    code = "import configurable_rag,sys; assert not {'litellm','sqlalchemy','docling','qdrant_client','elasticsearch','fastapi','sentence_transformers'} & sys.modules.keys()"
    subprocess.run([sys.executable, "-c", code], check=True)
