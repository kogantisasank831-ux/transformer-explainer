"""The setup page and the package must agree. The page's own rules run in Node, then the package reads the file."""

from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from test_settings import FILLED, QUERIES, clean_environment, folder  # noqa: F401

from configurable_rag import load_config
from configurable_rag.check import extras
from configurable_rag.errors import ConfigurationError
from configurable_rag.settings import BY_NAME, GROUPS, SETTINGS
from configurable_rag.setup_page import EXTRAS, MAIN, REQUIRED, SUGGESTED, WHEN, render_page

ROOT = Path(__file__).parents[1]
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
CASES = 400
JOBS = "".join(
    f"  {name}: {{tool: {name}, id_column: id, text_columns: [name]}}\n" for name in ("orders", "staff")
)


def node(tmp_path: Path, code: str, value: Any) -> Any:
    logic = re.search(r'<script id="logic">(.*?)</script>', render_page(), re.DOTALL)
    script = tmp_path / "logic.js"
    script.write_text(f"{logic[1]}\nconst input = {json.dumps(value)};\nconsole.log(JSON.stringify({code}));")
    done = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_page_is_current_and_covers_every_setting() -> None:
    assert (ROOT / "setup.html").read_text(encoding="utf-8") == render_page()
    names = {*MAIN, *WHEN, *REQUIRED, *SUGGESTED}
    names |= set(re.findall(r"RAG_\w+", " ".join([*WHEN.values(), *(rule for _, rule in EXTRAS)])))
    assert names <= BY_NAME.keys()
    assert set(GROUPS) == {setting.group for setting in SETTINGS}
    # A detail of a part must not be asked for while the part is off.
    always = {setting.name for setting in SETTINGS if not setting.needs and setting.name not in WHEN}
    always -= {setting.name for setting in SETTINGS if setting.kind == "switch"}
    assert always == {
        "RAG_POSTGRES_URL",
        "RAG_TABLE_PREFIX",
        "RAG_HISTORY_DAYS",
        "RAG_RESUME_HOURS",
        "RAG_MAX_MODEL_CALLS",
        "RAG_REQUEST_SECONDS",
    }


@needs_node
def test_page_starts_without_search_and_ingestion(tmp_path: Path) -> None:
    code = (
        "input.map(change => { const v = {...start(), ...change}; v.RAG_AI_MODEL = 'openai/a'; "
        "return [problems(v).map(p => p.name), extras(v), file(v)]; })"
    )
    files, pdf = {"RAG_CONTEXT_FILES_ENABLED": True}, {"RAG_FILE_TYPES": "md,pdf"}
    first, small, with_pdf = node(tmp_path, code, [{}, files, {**files, **pdf}])
    assert first[0] == ["RAG_CONTEXT_FILES_ENABLED"] and first[1] == ["llm"]
    assert small[:2] == [[], ["llm"]] and "RAG_SEARCH_ENABLED=false" in small[2]
    assert "RAG_SPLIT" not in small[2] and "RAG_INGESTION" not in small[2]
    assert with_pdf[:2] == [[], ["llm", "files"]]


def test_page_cannot_contact_anything() -> None:
    page = render_page()
    assert "default-src 'none'" in page and "connect-src" not in page
    assert not re.findall(r"""(?:src|href)\s*=\s*["']?https?:|fetch\(|XMLHttpRequest|sendBeacon""", page)


def random_choices(seed: int) -> dict[str, Any]:
    pick = random.Random(seed)
    values: dict[str, Any] = {}
    likely = pick.choice([0.1, 0.4, 0.8])
    for setting in SETTINGS:
        if setting.kind == "switch":
            values[setting.name] = pick.random() < likely
            if setting.name == "RAG_AI_CHOOSES_QUERIES":
                values[setting.name] = pick.choice(["", "", True, False])
            if setting.name in ("RAG_AI_ENABLED", "RAG_SEARCH_ENABLED", "RAG_INGESTION_ENABLED"):
                values[setting.name] = pick.random() < 0.85
            if setting.name == "RAG_CONTEXT_FILES_ENABLED":
                values[setting.name] = pick.random() < 0.5
        elif setting.choices:
            values[setting.name] = pick.choice(setting.choices)
            if setting.name == "RAG_SEARCH_METHOD":
                values[setting.name] = pick.choice(["", "", "", *setting.choices])
        elif setting.name in FILLED or setting.name.endswith("_MODEL"):
            values[setting.name] = FILLED.get(setting.name, "openai/m") if pick.random() < 0.95 else ""
    values["RAG_SPLIT_SIZE"] = pick.choice(["1200", "1200", "300", "100"])
    values["RAG_PER_CALL_METHODS"] = pick.choice(["", "", "docling,ocr", "llm", "tesseract,vlm"])
    kinds = ["txt", "md", "pdf", "docx", "html", *(["png"] if pick.random() < 0.3 else [])]
    values["RAG_FILE_TYPES"] = ",".join(["md", *pick.sample(kinds, pick.randint(0, 3))])
    values["RAG_SEARCH_MARIADB_URL"] = "mysql://u:p@localhost/x"
    values["RAG_ELASTICSEARCH_URL"] = values["RAG_QDRANT_URL"] = "http://localhost:1"
    local = {
        name: pick.random() < 0.5
        for name in ("RAG_POSTGRES_URL", "RAG_SEARCH_MARIADB_URL", "RAG_ELASTICSEARCH_URL", "RAG_QDRANT_URL")
    }
    return {**values, "docker": local, "password": "p4ss"}


@needs_node
def test_every_combination_the_page_accepts_works_and_the_others_do_not(tmp_path: Path) -> None:
    states = [random_choices(seed) for seed in range(CASES)]
    code = (
        "input.map(change => { const v = {...start(), ...change}; "
        "return {file: file(v), extras: extras(v), problems: problems(v)}; })"
    )
    accepted = 0
    for number, made in enumerate(node(tmp_path, code, states)):
        base = folder(tmp_path / "case")
        (base / "queries.yaml").write_text(QUERIES + JOBS)
        (base / ".env").write_text(made["file"])
        try:
            config = load_config(base)
        except ConfigurationError as exc:
            assert made["problems"], f"case {number}: the page accepted this, but: {exc}\n{made['file']}"
            continue
        # A missing address is noticed when the package connects.
        assert {problem["name"] for problem in made["problems"]} <= {"RAG_POSTGRES_URL"}, (
            f"case {number}: {made['problems']}\n{made['file']}"
        )
        assert made["extras"] == [name for name, _ in EXTRAS if name in extras(config)], made["file"]
        accepted += 1
    assert accepted > CASES / 5 and accepted < CASES


@needs_node
def test_a_file_can_be_loaded_again(tmp_path: Path) -> None:
    states = [random_choices(seed) for seed in range(100)]
    code = "input.map(change => { const v = {...start(), ...change}; return [file(v), file(read(file(v), 'x'))]; })"
    for before, after in node(tmp_path, code, states):
        assert before == after


@needs_node
@pytest.mark.parametrize("password", ["a b#c", "it's", 'q"q', "p@s:s/w?%d", "$HOME\\n", "ü€", "x}{`"])
def test_awkward_passwords_survive(password: str, tmp_path: Path) -> None:
    from sqlalchemy import make_url

    code = (
        "(() => { const v = start(); v.docker.RAG_POSTGRES_URL = false; v.RAG_CONTEXT_FILES_ENABLED = true; v.RAG_AI_MODEL = 'openai/a'; "
        "v.RAG_AI_KEY = input; v.RAG_POSTGRES_URL = address(DATABASES.RAG_POSTGRES_URL, "
        "{host: 'h', port: '5432', database: 'd', user: 'u', password: input}); "
        "const again = read(file(v), ''); "
        "return [file(v), split(again.RAG_POSTGRES_URL).password, again.RAG_AI_KEY]; })()"
    )
    text, *again = node(tmp_path, code, password)
    assert again == [password, password]
    base = folder(tmp_path / "case")
    (base / ".env").write_text(text, encoding="utf-8")
    load_config(base)
    import os

    assert os.environ["RAG_AI_KEY"] == password
    assert make_url(os.environ["RAG_POSTGRES_URL"]).password == password


def test_download_is_complete_and_private(tmp_path: Path) -> None:
    import sys
    import zipfile

    if subprocess.run(
        ["git", "ls-files", "--error-unmatch", "start.py"], cwd=ROOT, capture_output=True
    ).returncode:
        pytest.skip("Not in a git checkout")
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_download.py"), str(tmp_path)],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    names = {name.split("/", 1)[1] for name in zipfile.ZipFile(done.stdout.strip()).namelist()}
    guide = (ROOT / "START_HERE.md").read_text()
    assert {"setup.html", "start.py", "compose.yaml", "queries.yaml", "docker/vector.sql"} <= names
    for mentioned in re.findall(r"(?:documents|examples|docs)/[\w./]+\.\w+", guide + render_page()):
        assert mentioned in names, mentioned
    assert not {name for name in names if name.endswith((".env", ".db", ".pyc")) or "WORK_PROGRESS" in name}
