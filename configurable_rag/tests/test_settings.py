"""The .env file: every switch works from it alone, and mistakes are named."""

from __future__ import annotations

import json
import os
import re
import typing
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from configurable_rag import Config, Rag, load_config
from configurable_rag.check import check, models_in_use
from configurable_rag.config import Feature
from configurable_rag.errors import ConfigurationError
from configurable_rag.settings import BY_NAME, SETTINGS, get, quoted, render_env, render_files

ROOT = Path(__file__).parents[1]
QUERIES = """
tools:
  stock:
    source: mariadb
    description: Stock of an item
    query_file: stock.sql
    parameters: {item: {type: string}}
  orders:
    source: mysql
    description: Orders
    query_file: stock.sql
    parameters: {item: {type: string}}
  staff:
    source: postgresql
    description: Staff
    query_file: stock.sql
    parameters: {item: {type: string}}
jobs:
  items: {tool: stock, id_column: id, text_columns: [name]}
"""
# Everything a switch may need, so a test can turn on any single one.
FILLED = {
    "RAG_POSTGRES_URL": "postgresql://u:p@localhost/x",
    "RAG_AI_MODEL": "openai/a",
    "RAG_EMBEDDING_MODEL": "openai/e",
    "RAG_EMBEDDING_DIMENSIONS": "8",
    "RAG_RERANKING_MODEL": "r",
    "RAG_ESCALATION_MODEL": "openai/s",
    "RAG_BACKUP_MODEL": "openai/b",
    "RAG_JSON_SCHEMA_FILE": "schema.json",
    "RAG_FIELDS_FILE": "fields.yaml",
    "RAG_ACCESS_RECORD_FIELD": "rfq_id",
    "RAG_ACCESS_RECORD_PATTERN": "RFQ-[0-9]+",
    "RAG_API_KEY": "k",
    "RAG_SPLIT_SEPARATOR": "---",
    "RAG_SPLIT_TOKENIZER": "org/tokenizer",
    "RAG_TOPIC_PROMPT": "Travel",
    **{f"RAG_OWN_RULE_{number}_PROMPT": 'Don\'t mention $prices # or "x"' for number in (1, 2, 3)},
    "RAG_MARIADB_URL": "mysql://u:p@localhost/x",
    "RAG_MYSQL_URL": "mysql://u:p@localhost/x",
    "RAG_BUSINESS_POSTGRES_URL": "postgresql://u:p@localhost/x",
}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in list(os.environ):
        if name.startswith("RAG_"):
            monkeypatch.delenv(name)
    monkeypatch.setattr("configurable_rag.settings._loaded", {})
    monkeypatch.setattr(os, "environ", os.environ.copy())


def folder(path: Path, **values: str) -> Path:
    path.mkdir(exist_ok=True)
    (path / "queries.yaml").write_text(QUERIES)
    (path / "stock.sql").write_text("SELECT id, name FROM items WHERE name = :item")
    (path / "fields.yaml").write_text("fields: {updated_at: {type: string}}")
    (path / "schema.json").write_text('{"type": "object"}')
    lines = [f"{name}={quoted(value)}\n" for name, value in values.items()]
    (path / ".env").write_text("".join(lines), encoding="utf-8")
    return path


def switches(model: type[BaseModel] = Config, prefix: str = "") -> list[str]:
    found = []
    for name, field in model.model_fields.items():
        for kind in (field.annotation, *typing.get_args(field.annotation)):
            if isinstance(kind, type) and issubclass(kind, BaseModel):
                found += [f"{prefix}{name}.enabled"] if issubclass(kind, Feature) else []
                found += switches(kind, f"{prefix}{name}.")
    return found


def test_every_switch_of_the_configuration_has_a_setting() -> None:
    known = {setting.path for setting in SETTINGS}
    # guardrails.custom holds rules with names of their own; retrieval follows storage;
    # live_data follows the databases that are on
    assert set(switches()) - known == {"retrieval.enabled", "live_data.enabled", "guardrails.custom.enabled"}
    assert all(need in BY_NAME for setting in SETTINGS for need in (*setting.needs, *setting.requires))


SWITCHES = [setting for setting in SETTINGS if setting.kind == "switch"]


@pytest.mark.parametrize("setting", SWITCHES, ids=lambda setting: setting.name)
def test_each_switch_works_from_env_alone(setting: Any, tmp_path: Path) -> None:
    values = {**FILLED, "RAG_SEARCH_ENABLED": "true"}  # one source to answer from

    def turn_on(name: str) -> None:
        values[name] = "true"
        for need in BY_NAME[name].needs:
            turn_on(need)

    turn_on(setting.name)
    if setting.name in ("RAG_AI_CHOOSES_QUERIES", "RAG_DATA_SUMMARY_ENABLED", "RAG_DATABASE_IMPORT_ENABLED"):
        values["RAG_MARIADB_ENABLED"] = "true"

    def state(value: str, name: str) -> Any:
        config = load_config(folder(tmp_path / name, **{**values, setting.name: value})).model_dump()
        if setting.path:
            return get(config, setting.path)
        source = {"RAG_BUSINESS_POSTGRES_ENABLED": "postgresql"}.get(setting.name)
        return (source or setting.name.split("_")[1].lower()) in config["live_data"]["sources"]

    assert state("true", "on") is True
    if setting.name == "RAG_AI_ENABLED" or setting.name == "RAG_SEARCH_ENABLED":
        # Another source, and nothing that depends on the switch.
        kept = ("RAG_POSTGRES_URL", "RAG_AI_MODEL", "RAG_MARIADB_URL")
        values = {name: FILLED[name] for name in kept} | {"RAG_MARIADB_ENABLED": "true"}
    assert state("false", "off") is False


def test_nothing_is_searched_or_ingested_unless_switched_on(tmp_path: Path) -> None:
    postgres = {"RAG_POSTGRES_URL": "postgresql://u:p@localhost/x"}
    for number, more in enumerate(({}, {"RAG_AI_MODEL": "openai/a"})):
        with pytest.raises(ConfigurationError, match="nothing to answer from.*RAG_CONTEXT_FILES_ENABLED"):
            load_config(folder(tmp_path / str(number), **postgres, **more))
    sql = {"RAG_MARIADB_ENABLED": "true", "RAG_MARIADB_URL": "mysql://u:p@localhost/x"}
    for number, more in enumerate((sql, {**sql, "RAG_AI_MODEL": "openai/a"})):
        cfg = load_config(folder(tmp_path / f"sql{number}", **postgres, **more))
        assert cfg.live_data.enabled and cfg.generation.enabled is bool(number)
        assert not (cfg.storage.enabled or cfg.retrieval.enabled or cfg.ingestion.enabled)


def test_document_search_needs_one_switch(tmp_path: Path) -> None:
    on = {"RAG_POSTGRES_URL": "postgresql://u:p@localhost/x", "RAG_SEARCH_ENABLED": "true"}
    cfg = load_config(folder(tmp_path / "a", **on))
    assert cfg.storage.backend == "pgvector" and cfg.storage.connection_env == "RAG_POSTGRES_URL"
    assert cfg.retrieval.strategy == "keyword" and cfg.ingestion.enabled and not cfg.generation.enabled
    cfg = load_config(folder(tmp_path / "b", **on, RAG_AI_MODEL="openai/a"))
    assert cfg.generation.enabled and cfg.models["ai"].model == "openai/a"
    assert not cfg.live_data.enabled and not cfg.sessions.enabled


def test_everything_on_at_once(tmp_path: Path) -> None:
    values = {**FILLED, **{setting.name: "true" for setting in SWITCHES}, "RAG_CHECK_MODEL": "openai/c"}
    values["RAG_AI_CHOOSES_QUERIES"] = "false"  # planning does the same job
    values["RAG_ROUTING_ENABLED"] = "false"
    cfg = load_config(
        folder(tmp_path / "all", **values, RAG_SEARCH_DATABASE="qdrant", RAG_QDRANT_URL="http://q")
    )
    assert cfg.storage.backend == "qdrant" and cfg.retrieval.strategy == "hybrid"
    assert cfg.confidence.evaluator_model == "check" and cfg.planning.model == "ai"
    assert cfg.fallback.models == {"ai": ["backup"], "check": ["backup"]}
    assert set(cfg.live_data.sources) == {"mariadb", "mysql", "postgresql"} and cfg.db_ingestion.jobs
    assert set(models_in_use(cfg)) == {"ai", "check", "strong", "embedding", "backup"}


def test_switching_a_database_off_hides_its_queries_and_imports(tmp_path: Path) -> None:
    values = {**FILLED, "RAG_MARIADB_ENABLED": "true", "RAG_MYSQL_ENABLED": "true"}
    cfg = load_config(folder(tmp_path / "both", **values))
    assert set(cfg.live_data.tools) == {"stock", "orders"} and cfg.live_data.auto_route
    cfg = load_config(folder(tmp_path / "one", **{**values, "RAG_MARIADB_ENABLED": "false"}))
    assert set(cfg.live_data.tools) == {"orders"} and not cfg.db_ingestion.jobs


@pytest.mark.parametrize(
    ("values", "message"),
    [
        (
            {"RAG_SEARCH_ENABLED": "true", "RAG_SEARCH_DATABASE": "elasticsearch"},
            "RAG_SEARCH_DATABASE=elasticsearch needs RAG_ELASTICSEARCH_URL",
        ),
        ({"RAG_SEARCH_DATABASE": "oracle"}, "RAG_SEARCH_DATABASE must be one of: postgresql"),
        ({"RAG_SERCH_DATABASE": "qdrant"}, "Unknown settings in .env: RAG_SERCH_DATABASE"),
        ({"RAG_ANSWER_CHECK_ENABLED": "true"}, "RAG_ANSWER_CHECK_ENABLED needs RAG_AI_ENABLED to be on"),
        ({"RAG_AI_ENABLED": "true"}, "RAG_AI_ENABLED needs RAG_AI_MODEL to be filled in"),
        ({"RAG_MARIADB_ENABLED": "true"}, "RAG_MARIADB_ENABLED needs RAG_MARIADB_URL to be filled in"),
        ({"RAG_SEARCH_METHOD": "hybrid"}, "RAG_SEARCH_METHOD=hybrid needs RAG_EMBEDDING_ENABLED"),
        ({"RAG_API_ENABLED": "true"}, "RAG_API_ENABLED needs RAG_API_KEY"),
        ({"RAG_SEARCH_RESULTS": "s3cret"}, "RAG_SEARCH_RESULTS must be a number"),
        ({"RAG_API_SCOPE": "alice"}, "RAG_API_SCOPE must look like name=value"),
    ],
)
def test_mistakes_name_the_setting(values: dict[str, str], message: str, tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as caught:
        load_config(folder(tmp_path / "x", RAG_POSTGRES_URL="postgresql://u:p@localhost/x", **values))
    assert message in str(caught.value) and "s3cret" not in str(caught.value)


def test_env_wins_over_yaml_and_leaves_the_rest(tmp_path: Path) -> None:
    path = folder(tmp_path / "x", RAG_ANSWER_CHECK_ENABLED="true", RAG_SEARCH_RESULTS="7")
    settings = {
        "models": {"primary": {"model": "openai/x"}},
        "storage": {"enabled": True, "backend": "sqlite"},
        "retrieval": {"enabled": True},
        "generation": {"enabled": True, "model": "primary"},
    }
    (path / "rag.yaml").write_text(json.dumps(settings))
    cfg = load_config(path)
    assert cfg.storage.backend == "sqlite" and cfg.retrieval.top_k == 7 and not cfg.ingestion.enabled
    assert cfg.confidence.evaluator_model == cfg.generation.model == "primary"
    (path / ".env").write_text("RAG_AI_MODEL=openai/y\n")
    assert load_config(path).generation.model == "ai"
    (path / ".env").write_text("")
    assert load_config(path) == Config.model_validate(settings)


def test_passwords_survive_and_variables_that_are_set_win(tmp_path: Path, monkeypatch: Any) -> None:
    password = """p$HOME #1'"\\x=é"""
    on = {"RAG_SEARCH_ENABLED": "true"}
    path = folder(tmp_path / "x", RAG_POSTGRES_URL="postgresql://u:p@one/x", RAG_AI_KEY=password, **on)
    load_config(path)
    assert os.environ["RAG_AI_KEY"] == password
    # Another folder must never inherit this folder's database.
    load_config(folder(tmp_path / "y", RAG_POSTGRES_URL="postgresql://u:p@two/x", **on))
    assert os.environ["RAG_POSTGRES_URL"].endswith("two/x") and "RAG_AI_KEY" not in os.environ
    monkeypatch.setenv("RAG_POSTGRES_URL", "postgresql://u:p@server/x")
    load_config(path)
    assert os.environ["RAG_POSTGRES_URL"].endswith("server/x")


def test_windows_mistakes(tmp_path: Path) -> None:
    path = folder(tmp_path / "x")
    text = "\ufeffRAG_POSTGRES_URL=postgresql://u:p@h/x\r\nRAG_AI_MODEL=\r\nRAG_SEARCH_ENABLED=true\r\n"
    (path / ".env").write_bytes(text.encode())
    assert load_config(path).storage.enabled and os.environ["RAG_POSTGRES_URL"] == "postgresql://u:p@h/x"
    (path / ".env").rename(path / ".env.txt")
    with pytest.raises(ConfigurationError, match="Rename .env.txt to .env"):
        load_config(path)
    (tmp_path / "empty").mkdir()
    with pytest.raises(ConfigurationError, match="No .env, config folder or rag.yaml found"):
        load_config(tmp_path / "empty")


def test_generated_files_are_current(tmp_path: Path) -> None:
    starter = ROOT / "examples/starter"
    assert (starter / ".env.example").read_text(encoding="utf-8") == render_env()
    assert not re.search(r"^RAG_\w+=.", render_env(), re.MULTILINE)
    for name, text in render_files().items():
        assert (starter / name).read_text(encoding="utf-8") == text
        assert not re.search(r"^\w*(password|_key|secret)\w*:", text, re.MULTILINE)


def test_check_reports_each_part_without_secrets(tmp_path: Path) -> None:
    path = folder(
        tmp_path / "x",
        RAG_POSTGRES_URL="postgresql://u:hunter22@127.0.0.1:1/x",
        RAG_SEARCH_ENABLED="true",
        RAG_SEARCH_DATABASE="sqlite",
        RAG_MARIADB_ENABLED="true",
        RAG_MARIADB_URL="mysql://u:hunter22@127.0.0.1:1/x",
        RAG_AI_MODEL="openai/a",
        RAG_AI_URL="http://127.0.0.1:1/v1",
        RAG_AI_KEY="hunter22",
    )
    rows = check(load_config(path), path)
    assert [(row["part"], row["ok"]) for row in rows] == [
        ("PostgreSQL for chat history and audit trail", False),
        ("Document search (sqlite)", True),
        ("Business data (mariadb)", False),
        ("AI model (ai)", False),
    ]
    # Windows keeps trying a closed port until the time is up.
    assert re.search("refused|timeout expired", rows[0]["message"])
    assert "cannot be reached" in rows[3]["message"]
    assert "hunter22" not in json.dumps(rows)


def test_self_hosted_model_needs_no_key(tmp_path: Path, monkeypatch: Any) -> None:
    from configurable_rag.models import LiteLLMGateway

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    url = "postgresql://u:p@localhost/x"
    values = {"RAG_AI_MODEL": "openai/a", "RAG_AI_URL": "http://h/v1", "RAG_CONTEXT_FILES_ENABLED": "true"}
    path = folder(tmp_path / "x", RAG_POSTGRES_URL=url, **values)
    router = LiteLLMGateway(load_config(path))._router("ai")
    assert router.model_list[0]["litellm_params"]["api_key"] == "not-needed"


def test_starter_files_work_together(tmp_path: Path) -> None:
    import shutil

    from configurable_rag.live import LiveTools

    path = tmp_path / "starter"
    shutil.copytree(ROOT / "examples/starter", path)
    secrets = {key: value for key, value in FILLED.items() if BY_NAME[key].kind == "secret"}
    (path / ".env").write_text(render_env(secrets))

    def change(file: str, **values: str) -> None:
        target = path / "config" / file
        text = target.read_text()
        for key, value in values.items():
            text, count = re.subn(rf"^{key}:.*$", f"{key}: {value}", text, flags=re.MULTILINE)
            assert count == 1
        target.write_text(text)

    with pytest.raises(ConfigurationError, match=r"context_files_enabled \(config/context.yaml\)"):
        load_config(path)  # as delivered, everything is off
    change("search.yaml", search_enabled="true", freshness_enabled="true", search_results="7")
    change("ingestion.yaml", fields_file="config/fields.yaml")
    change("sql.yaml", mariadb_enabled="true", database_import_enabled="true")
    config = load_config(path)
    assert config.metadata.fields and config.db_ingestion.jobs and config.retrieval.top_k == 7
    assert list(LiveTools(config, path).templates) == ["stock", "products"]
    with pytest.raises(ConfigurationError, match=r"sql_mode: both \(config/sql.yaml\) needs ai_enabled"):
        change("sql.yaml", sql_mode="both", sql_rules="Sold means paid.")
        load_config(path)
    change("model.yaml", ai_model="openai/a")
    live = load_config(path).live_data
    assert live.auto_route and live.written.model == "ai" and live.written.rules == "Sold means paid."
    assert list(live.written.tables["mariadb"]) == ["stock"]


def config_folder(path: Path, **files: str) -> Path:
    folder(path, RAG_POSTGRES_URL="postgresql://u:p@localhost/x")
    (path / "config").mkdir(exist_ok=True)
    for name, text in files.items():
        (path / "config" / f"{name}.yaml").write_text(text)
    return path


SEARCH = "search_enabled: true\nsearch_database: sqlite\n"


def test_files_variables_and_env_have_an_order(tmp_path: Path, monkeypatch: Any) -> None:
    path = config_folder(tmp_path / "x", search=SEARCH + "search_results: 3\n", tracking="")
    assert load_config(path).retrieval.top_k == 3
    (path / "rag.yaml").write_text("retrieval: {top_k: 2, candidate_count: 50}\nstorage: {enabled: false}")
    cfg = load_config(path)
    assert cfg.retrieval.top_k == 3 and cfg.retrieval.candidate_count == 50 and cfg.storage.enabled
    with (path / ".env").open("a") as env:
        env.write("RAG_SEARCH_RESULTS=4\n")
    assert load_config(path).retrieval.top_k == 4
    monkeypatch.setenv("RAG_SEARCH_RESULTS", "6")
    assert load_config(path).retrieval.top_k == 6
    # The files are not copied into the environment, where another folder could find them.
    assert "RAG_SEARCH_ENABLED" not in os.environ


def test_values_of_every_kind(tmp_path: Path) -> None:
    guard = """
guardrails_enabled: yes
guardrail_stages: [answer]
hide_personal_data:
  - email
  - iban
own_rule_1_enabled: true
own_rule_1_prompt: |
  Never name "a person": not even
    in a list.
own_rule_1_checks: answer
advanced:
  guardrails:
    custom:
      prices: {enabled: true, model: ai, prompt: No prices, applies_to: [answer], threshold: 0.9}
"""
    service = "api_enabled: true\napi_scope: {user_id: 7, team: a b}\n"
    path = config_folder(
        tmp_path / "x", search=SEARCH, guardrails=guard, service=service, model="ai_model: openai/a"
    )
    (path / ".env").open("a").write("RAG_API_KEY=k\n")
    cfg = load_config(path)
    rules = cfg.guardrails
    assert rules.stages == ["answer"] and rules.redact_types == ["email", "iban"]
    assert rules.custom["rule_1"].prompt == 'Never name "a person": not even\n  in a list.'
    assert rules.custom["prices"].threshold == 0.9 and set(rules.semantic()) == {"rule_1", "prices"}
    assert cfg.api.trusted_scope == {"user_id": "7", "team": "a b"}


@pytest.mark.parametrize(
    ("file", "text", "problem"),
    [
        (
            "model",
            "ai_key: hunter22",
            "ai_key in config/model.yaml is a secret: write it in .env as RAG_AI_KEY",
        ),
        ("model", "ai_modle: hunter22", "Unknown setting in config/model.yaml: ai_modle"),
        ("model", "topic_prompt: hunter22", "topic_prompt belongs in config/guardrails.yaml"),
        ("model", "ai_model: [hunter22]", "ai_model must be a single value"),
        ("model", "ai_model: a: hunter22", "model.yaml, line 1"),
        ("guardrail", "guardrails_enabled: true", "Unknown file config/guardrail.yaml.*guardrails.yaml"),
        ("guardrails", "guardrail_stages: []", "guardrail_stages needs at least one value"),
        ("ingestion", "file_types: [md, [hunter22]]", "file_types must be a simple list"),
        (
            "search",
            "search_method: vector",
            r"search_method: vector \(config/search.yaml\) needs embedding_enabled",
        ),
    ],
)
def test_mistakes_in_files_are_named(file: str, text: str, problem: str, tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match=problem) as caught:
        load_config(config_folder(tmp_path / "x", **{"search": SEARCH, file: text}))
    assert "hunter22" not in str(caught.value)


def test_an_older_env_can_be_split_up(tmp_path: Path) -> None:
    from configurable_rag.cli import write_config

    prompt = 'Say "no": it\'s # 1 \\ é'
    old = {"RAG_SEARCH_ENABLED": "true", "RAG_SEARCH_DATABASE": "sqlite", "RAG_FILE_TYPES": "md,pdf"}
    guards = {"RAG_GUARDRAILS_ENABLED": "true", "RAG_TOPIC_CHECK_ENABLED": "true", "RAG_TOPIC_PROMPT": prompt}
    path = folder(
        tmp_path / "x", RAG_POSTGRES_URL="postgresql://u:p@h/x", RAG_AI_MODEL="openai/a", **old, **guards
    )
    before = load_config(path)
    write_config(path / "config", path)
    lines = (path / ".env").read_text(encoding="utf-8").splitlines()
    (path / ".env").write_text("\n".join(line for line in lines if line.startswith("RAG_POSTGRES_URL")))
    assert load_config(path) == before and before.guardrails.topic.prompt == prompt


def test_ingest_and_search_from_a_folder(tmp_path: Path) -> None:
    path = folder(
        tmp_path / "x",
        RAG_POSTGRES_URL="postgresql://u:p@localhost/x",
        RAG_SEARCH_ENABLED="true",
        RAG_SEARCH_DATABASE="sqlite",
    )
    with Rag.from_folder(path) as rag:
        rag.initialize()
        rag.ingest_text("Annual leave is 20 days.", document_id="policy", source="policy")
        assert rag.retrieve("annual leave")[0].chunk.source == "policy"


def test_access_and_page_tokens_work_from_the_files_alone(tmp_path: Path) -> None:
    path = folder(tmp_path / "x", RAG_POSTGRES_URL="postgresql://u:p@localhost/x")
    (path / "config").mkdir()
    search = "search_enabled: true\naccess_enabled: true\n"
    (path / "config/search.yaml").write_text(search + "access_record_field: rfq_id\n")
    config = load_config(path)
    assert config.metadata.fields["allowed_people"].type == "list" and "rfq_id" in config.metadata.fields
    assert config.ingestion.min_page_tokens == 25
    (path / "config/ingestion.yaml").write_text("pdf_page_min_tokens: 60\n")
    assert load_config(path).ingestion.min_page_tokens == 60
    (path / "config/search.yaml").write_text(search + "access_record_pattern: RFQ-[0-9]+\n")
    with pytest.raises(ConfigurationError, match="access_record_pattern .* needs access_record_field"):
        load_config(path)
