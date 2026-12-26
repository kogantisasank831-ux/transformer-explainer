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
from configurable_rag.settings import BY_NAME, GROUPS, SETTINGS, render_files
from configurable_rag.setup_page import EXTRAS, MAIN, REQUIRED, SUGGESTED, WHEN, render_page

ROOT = Path(__file__).parents[1]
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
CASES = 400
JOBS = "".join(
    f"  {name}: {{tool: {name}, id_column: id, text_columns: [name]}}\n" for name in ("orders", "staff")
)
TABLES = "tables:\n" + "".join(
    f"  {name}: {{items: {{columns: {{name: Name}}}}}}\n" for name in ("mariadb", "mysql", "postgresql")
)


def save(base: Path, texts: dict[str, str]) -> Path:
    (base / "config").mkdir(exist_ok=True)
    for name, text in texts.items():
        (base / name).write_text(text, encoding="utf-8")
    return base


def node(tmp_path: Path, code: str, value: Any) -> Any:
    logic = re.search(r'<script id="logic">(.*?)</script>', render_page(), re.DOTALL)
    script = tmp_path / "logic.js"
    text = f"{logic[1]}\nconst input = {json.dumps(value)};\nconsole.log(JSON.stringify({code}));"
    script.write_text(text, encoding="utf-8")
    done = subprocess.run(["node", str(script)], capture_output=True, encoding="utf-8", check=True)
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
        "return [problems(v).map(p => p.name), extras(v), Object.values(texts(v)).join("
        ")]; })"
    )
    files, pdf = {"RAG_CONTEXT_FILES_ENABLED": True}, {"RAG_FILE_TYPES": "md,pdf"}
    first, small, with_pdf = node(tmp_path, code, [{}, files, {**files, **pdf}])
    assert first[0] == ["RAG_CONTEXT_FILES_ENABLED"] and first[1] == ["llm"]
    assert small[:2] == [[], ["llm"]] and "search_enabled: false" in small[2]
    assert "split_" not in small[2] and "ingestion_enabled:" not in small[2]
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
            if setting.kind == "list":
                values[setting.name] = ",".join(
                    pick.sample(setting.choices, pick.randint(1, len(setting.choices)))
                )
            if setting.name == "RAG_GUARDRAIL_STAGES":
                values[setting.name] = pick.choice([values[setting.name], ",".join(setting.choices), ""])
            if setting.name == "RAG_SEARCH_METHOD":
                values[setting.name] = pick.choice(["", "", "", *setting.choices])
        elif setting.name in FILLED or setting.name.endswith("_MODEL"):
            values[setting.name] = FILLED.get(setting.name, "openai/m") if pick.random() < 0.95 else ""
    values["RAG_RELEVANCE_MIN_SCORE"] = pick.choice(["", "0.5", "0", "1", "3"])
    values["RAG_QUERY_REWRITE_ATTEMPTS"] = pick.choice(["1", "2", "3", "3", "4"])
    values["RAG_ESCALATION_ATTEMPTS"] = pick.choice(["1", "2", "3", "3", "0"])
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
        "return {files: texts(v), extras: extras(v), problems: problems(v)}; })"
    )
    accepted = 0
    for number, made in enumerate(node(tmp_path, code, states)):
        base = folder(tmp_path / "case")
        (base / "queries.yaml").unlink()
        save(base, {**made["files"], "config/queries.yaml": QUERIES + JOBS + TABLES})
        made["file"] = "".join(made["files"].values())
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
    code = "input.map(change => { const v = {...start(), ...change}; return [texts(v), texts(read(texts(v), 'x'))]; })"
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
        "const again = read(texts(v), ''); "
        "return [texts(v), split(again.RAG_POSTGRES_URL).password, again.RAG_AI_KEY]; })()"
    )
    texts, *again = node(tmp_path, code, password)
    assert again == [password, password]
    base = folder(tmp_path / "case")
    load_config(save(base, texts))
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
    assert {
        "setup.html",
        "start.py",
        "compose.yaml",
        "LICENSE",
        "config/queries.yaml",
        "config/guardrails.yaml",
        "docker/vector.sql",
    } <= names
    for mentioned in re.findall(r"(?:documents|examples|docs|config)/[\w./]+\.\w+", guide + render_page()):
        assert mentioned in names, mentioned
    assert not {name for name in names if name.endswith((".env", ".db", ".pyc")) or "WORK_PROGRESS" in name}


PROMPTS = [
    "plain words",
    "no",
    "yes: it's # 1",
    'a "b" \\n c',
    "- x",
    "[a]",
    "{b}",
    "123",
    "one\ntwo: 2\n\n  three",
    "é ü €\u2028x",
    "@a",
    "*",
    "null",
    "a#b",
    "x ",
]


@needs_node
@pytest.mark.parametrize("prompt", PROMPTS)
def test_page_and_package_write_the_same_yaml(prompt: str, tmp_path: Path) -> None:
    on = {
        "RAG_CONTEXT_FILES_ENABLED": "true",
        "RAG_GUARDRAILS_ENABLED": "true",
        "RAG_TOPIC_CHECK_ENABLED": "true",
    }
    code = (
        "(() => { const v = start(); for (const n of input[1]) v[n] = true; v.RAG_AI_MODEL = 'openai/a'; v.RAG_TOPIC_PROMPT = input[0]; "
        "const mine = readYaml(input[2], 'config/guardrails.yaml').found.RAG_TOPIC_PROMPT; "
        "return [texts(v), read(texts(v), '').RAG_TOPIC_PROMPT, mine]; })()"
    )
    ours = render_files({**on, "RAG_TOPIC_PROMPT": prompt})
    texts, *again = node(tmp_path, code, [prompt, list(on), ours["config/guardrails.yaml"]])
    assert again == [prompt.strip()] * 2
    secret = {".env": "RAG_POSTGRES_URL=postgresql://u:p@localhost/x\n"}
    for number, made in enumerate((texts, {**ours, "config/model.yaml": "ai_model: openai/a"})):
        base = save(folder(tmp_path / str(number)), {**made, **secret})
        assert load_config(base).guardrails.topic.prompt == prompt.strip()


@needs_node
def test_page_reads_files_changed_by_hand(tmp_path: Path) -> None:
    text = """# my notes
guardrails_enabled: true   # on
"guardrail_stages":
  - question
  # not the documents
  - 'answer'
hide_personal_data: ["email", iban]  # two
topic_check_enabled: yes
topic_prompt: >
  Travel
  and expenses
blocked_message: Please ask
  the office.
injection_check_enabled: true
injection_prompt: 'It''s: "this"'
redact_pattern: ~
advanced:
  guardrails:
    custom:
      prices: {enabled: true, model: ai, prompt: No prices}
"""
    service = "api_enabled: true\napi_scope:\n  user_id: api\n  team: a b\n"
    code = "(() => { const v = read(input, ''); return [v, texts(v)]; })()"
    env = "RAG_POSTGRES_URL=postgresql://u:p@localhost/x\nRAG_API_KEY=k\nHTTP_PROXY=http://p\n"
    more = {
        ".env": env,
        "config/model.yaml": "ai_model: openai/a",
        "config/context.yaml": "context_files_enabled: true",
    }
    given = {"config/guardrails.yaml": text, "config/service.yaml": service, **more}
    v, texts = node(tmp_path, code, given)
    assert (
        v["RAG_TOPIC_PROMPT"] == "Travel and expenses"
        and v["RAG_BLOCKED_MESSAGE"] == "Please ask the office."
    )
    assert v["RAG_API_SCOPE"] == "user_id=api,team=a b" and v["RAG_REDACT_PATTERN"] == ""
    assert "prices" in texts["config/guardrails.yaml"] and "HTTP_PROXY" in texts[".env"]
    before, after = (
        load_config(save(folder(tmp_path / name), made)) for name, made in (("a", given), ("b", texts))
    )
    assert before == after and before.guardrails.custom["prices"].enabled
    assert before.guardrails.stages == ["question", "answer"]


def starter(tmp_path: Path) -> Any:
    import importlib.util

    shutil.copy(ROOT / "start.py", tmp_path / "start.py")
    spec = importlib.util.spec_from_file_location("start_copy", tmp_path / "start.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@needs_node
@pytest.mark.parametrize("unpacked", [False, True])
def test_the_download_finds_its_place(unpacked: bool, tmp_path: Path) -> None:
    import zipfile

    code = "(() => { const v = start(); v.password = 'new'; v.RAG_BLOCKED_MESSAGE = 'é'; return zip(texts(v)).map(b => [...b]).flat(); })()"
    data = bytes(node(tmp_path, code, None))
    (tmp_path / "logic.js").unlink()
    module, archive = starter(tmp_path), tmp_path / "rag-settings (1).zip"
    archive.write_bytes(data)
    if unpacked:
        with zipfile.ZipFile(archive) as opened:
            assert opened.testzip() is None
            opened.extractall(tmp_path / "rag-settings")
        archive.unlink()
    (tmp_path / "config").mkdir()
    (tmp_path / "config/queries.yaml").write_text("mine")
    (tmp_path / "config/sql.yaml").write_text("old")
    (tmp_path / ".env").write_text("RAG_TABLE_PREFIX=x\nLOCAL_POSTGRES_PASSWORD=first\n")
    module.find_settings()
    module.find_env()
    env = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "rag:first@localhost" in env and "LOCAL_POSTGRES_PASSWORD=first" in env
    assert (tmp_path / "config/queries.yaml").read_text() == "mine"
    assert (tmp_path / "config.old/sql.yaml").read_text() == "old" and (
        tmp_path / "config/sql.yaml"
    ).read_text() != "old"
    assert sorted(path.name for path in tmp_path.iterdir() if path.name != "__pycache__") == [
        ".env", ".env.old", "config", "config.old", "start.py",
    ]  # fmt: skip


@pytest.mark.parametrize("name", ["../evil", "config/../../evil.yaml", "config/queries.sql", "start.py"])
def test_a_foreign_archive_is_refused(name: str, tmp_path: Path) -> None:
    import zipfile

    module = starter(tmp_path)
    with zipfile.ZipFile(tmp_path / "rag-settings.zip", "w") as archive:
        archive.writestr(".env", "RAG_X=1")
        archive.writestr(name, "x")
    with pytest.raises(SystemExit, match="not from the setup page"):
        module.find_settings()
    assert not (tmp_path / "config").exists() and not (tmp_path.parent / "evil").exists()


def test_choices_that_share_a_word_have_labels_of_their_own() -> None:
    page = render_page()
    own = page[page.index("const OWN_WORDS") : page.index("const SERVERS")]
    words = page[page.index("const WORDS") : page.index("const OWN_WORDS")]
    shared: dict[str, list[str]] = {}
    for setting in SETTINGS:
        for choice in setting.choices if setting.kind == "choice" else ():
            shared.setdefault(choice, []).append(setting.name)
    # The word "ai" is about SQL in one place and about the judge of search results in another.
    assert "RAG_RELEVANCE_METHOD" in shared["ai"] and "ai:" in words
    for choice in BY_NAME["RAG_RELEVANCE_METHOD"].choices:
        assert f"{choice}:" in own
