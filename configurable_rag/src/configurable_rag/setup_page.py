"""The setup page: one HTML file that turns choices into .env and the files of config/, without a server.

Names, labels, defaults and rules come from SETTINGS. This file only adds how the page shows them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, get_args

from pydantic import BaseModel

from . import __version__
from .config import Config, SplitMethod
from .settings import EARLIER, FIELDS_FILE, GROUPS, SETTINGS, Setting

TEMPLATE = Path(__file__).with_name("setup_page.html")
MARK = "/*SETTINGS*/null"

# Shown at once. The rest is behind "More settings".
MAIN = {
    "RAG_POSTGRES_URL",
    "RAG_CONTEXT_FILES_ENABLED",
    "RAG_SEARCH_ENABLED",
    "RAG_INGESTION_ENABLED",
    "RAG_SEARCH_DATABASE",
    "RAG_SEARCH_MARIADB_URL",
    "RAG_ELASTICSEARCH_URL",
    "RAG_ELASTICSEARCH_KEY",
    "RAG_QDRANT_URL",
    "RAG_QDRANT_KEY",
    "RAG_EMBEDDING_ENABLED",
    "RAG_EMBEDDING_PROVIDER",
    "RAG_EMBEDDING_MODEL",
    "RAG_EMBEDDING_URL",
    "RAG_EMBEDDING_KEY",
    "RAG_EMBEDDING_DIMENSIONS",
    "RAG_ACCESS_ENABLED",
    "RAG_ACCESS_RECORD_FIELD",
    "RAG_ACCESS_RECORD_PATTERN",
    "RAG_RERANKING_ENABLED",
    "RAG_RERANKING_MODEL",
    "RAG_QUERY_REWRITE_ENABLED",
    "RAG_QUERY_REWRITE_ATTEMPTS",
    "RAG_RELEVANCE_SCORING_ENABLED",
    "RAG_RELEVANCE_METHOD",
    "RAG_RELEVANCE_MIN_SCORE",
    "RAG_FILE_TYPES",
    "RAG_PDF_METHOD",
    "RAG_PDF_PAGE_CHECK_ENABLED",
    "RAG_PDF_PAGE_CHECK_METHOD",
    "RAG_PDF_PAGE_MIN_TOKENS",
    "RAG_IMAGE_METHOD",
    "RAG_SPLIT_METHOD",
    "RAG_SPLIT_SIZE",
    "RAG_SPLIT_OVERLAP",
    "RAG_SPLIT_SEPARATOR",
    "RAG_SPLIT_TOKENIZER",
    "RAG_VISION_MODEL",
    "RAG_VISION_URL",
    "RAG_VISION_KEY",
    "RAG_AI_ENABLED",
    "RAG_AI_MODEL",
    "RAG_AI_URL",
    "RAG_AI_KEY",
    "RAG_ANSWER_CHECK_ENABLED",
    "RAG_ANSWER_CHECK_METHOD",
    "RAG_ESCALATION_ENABLED",
    "RAG_ESCALATION_ATTEMPTS",
    "RAG_PLANNING_ENABLED",
    "RAG_PLANNING_MODEL",
    "RAG_PLANNING_URL",
    "RAG_PLANNING_KEY",
    "RAG_PLANNING_STEPS_ENABLED",
    "RAG_PLANNING_MAX_STEPS",
    "RAG_QUESTION_ROUTING_ENABLED",
    "RAG_ROUTER_MODEL",
    "RAG_ROUTER_URL",
    "RAG_ROUTER_KEY",
    "RAG_EVIDENCE_CHECK_ENABLED",
    "RAG_GUARDRAILS_ENABLED",
    "RAG_GUARDRAIL_STAGES",
    "RAG_BLOCKED_MESSAGE",
    "RAG_HIDE_PERSONAL_DATA",
    "RAG_PERSONAL_DATA_CHECKS",
    "RAG_TOPIC_CHECK_ENABLED",
    "RAG_TOPIC_PROMPT",
    "RAG_INJECTION_CHECK_ENABLED",
    "RAG_INJECTION_PROMPT",
    "RAG_INJECTION_CHECKS",
    "RAG_CONTENT_SAFETY_ENABLED",
    "RAG_CONTENT_SAFETY_PROMPT",
    "RAG_CONTENT_SAFETY_CHECKS",
    "RAG_OWN_RULE_1_ENABLED",
    "RAG_OWN_RULE_1_PROMPT",
    "RAG_OWN_RULE_1_CHECKS",
    "RAG_CHAT_ENABLED",
    "RAG_MARIADB_ENABLED",
    "RAG_MARIADB_URL",
    "RAG_MYSQL_ENABLED",
    "RAG_MYSQL_URL",
    "RAG_BUSINESS_POSTGRES_ENABLED",
    "RAG_BUSINESS_POSTGRES_URL",
    "RAG_SQL_MODE",
    "RAG_SQL_RULES",
    "RAG_CHAT_PAGE_ENABLED",
    "RAG_STREAMING_ENABLED",
    "RAG_STREAMING_BEFORE_SOURCE_CHECK",
    "RAG_API_ENABLED",
    "RAG_API_KEY",
    "RAG_API_DOCUMENTS_ENABLED",
    "RAG_METRICS_ENABLED",
    "RAG_FEEDBACK_ENABLED",
}

OFFICE = " | ".join(f"RAG_FILE_TYPES~{kind}" for kind in ("docx", "pptx", "html", "csv", "xlsx"))
BUSINESS = "RAG_MARIADB_ENABLED | RAG_MYSQL_ENABLED | RAG_BUSINESS_POSTGRES_ENABLED"
ASKING = " | ".join(f"{part} & RAG_AI_ENABLED" for part in BUSINESS.split(" | "))
WRITING = "RAG_SQL_MODE=ai | RAG_SQL_MODE=both"
CHECKS = (
    "RAG_ANSWER_CHECK_ENABLED | RAG_EVIDENCE_CHECK_ENABLED"
    " | RAG_INJECTION_CHECK_ENABLED | RAG_CONTENT_SAFETY_ENABLED | RAG_TOPIC_CHECK_ENABLED"
    " | RAG_OWN_RULE_1_ENABLED | RAG_OWN_RULE_2_ENABLED | RAG_OWN_RULE_3_ENABLED"
)
SPLITTERS = [method for method in get_args(SplitMethod) if method != "none"]


def reads_with(method: str) -> str:
    """The choices that make the package use an extraction method."""
    places = ("PDF_METHOD=", "PDF_PAGE_CHECK_METHOD=", "IMAGE_METHOD=", "PER_CALL_METHODS~")
    return " | ".join(f"RAG_{place}{method}" for place in places)


# When a setting has a meaning, besides its `needs`. "A & B" is both, "A | B" is either, "A=x" compares a
# choice, and "A~x" looks in a list.
WHEN = {
    "RAG_CONTEXT_FOLDER": "RAG_CONTEXT_FILES_ENABLED",
    "RAG_CONTEXT_MAX_CHARS": "RAG_CONTEXT_FILES_ENABLED",
    "RAG_SEARCH_MARIADB_URL": "RAG_SEARCH_DATABASE=mariadb",
    "RAG_ELASTICSEARCH_URL": "RAG_SEARCH_DATABASE=elasticsearch",
    "RAG_ELASTICSEARCH_KEY": "RAG_SEARCH_DATABASE=elasticsearch",
    "RAG_QDRANT_URL": "RAG_SEARCH_DATABASE=qdrant",
    "RAG_QDRANT_KEY": "RAG_SEARCH_DATABASE=qdrant",
    "RAG_SEARCH_METHOD": "RAG_SEARCH_ENABLED",
    "RAG_SEARCH_RESULTS": "RAG_SEARCH_ENABLED",
    "RAG_VECTOR_INDEX": (
        "RAG_SEARCH_DATABASE=postgresql & RAG_EMBEDDING_ENABLED"
        " | RAG_SEARCH_DATABASE=mariadb & RAG_EMBEDDING_ENABLED"
    ),
    "RAG_EMBEDDING_PROVIDER": "RAG_EMBEDDING_ENABLED",
    "RAG_EMBEDDING_MODEL": "RAG_EMBEDDING_ENABLED",
    "RAG_EMBEDDING_URL": "RAG_EMBEDDING_PROVIDER=api",
    "RAG_EMBEDDING_KEY": "RAG_EMBEDDING_PROVIDER=api",
    "RAG_EMBEDDING_DIMENSIONS": "RAG_EMBEDDING_ENABLED",
    **dict.fromkeys(
        ("RAG_ACCESS_PEOPLE_FIELD", "RAG_ACCESS_USER", "RAG_ACCESS_RECORD_FIELD"), "RAG_ACCESS_ENABLED"
    ),
    "RAG_ACCESS_RECORD_PATTERN": "RAG_ACCESS_ENABLED & RAG_ACCESS_RECORD_FIELD",
    "RAG_RERANKING_MODEL": "RAG_RERANKING_ENABLED",
    "RAG_QUERY_REWRITE_ATTEMPTS": "RAG_QUERY_REWRITE_ENABLED",
    **dict.fromkeys(("RAG_RELEVANCE_METHOD", "RAG_RELEVANCE_MIN_SCORE"), "RAG_RELEVANCE_SCORING_ENABLED"),
    "RAG_FRESHNESS_FIELD": "RAG_FRESHNESS_ENABLED",
    "RAG_FILE_TYPES": "RAG_INGESTION_ENABLED | RAG_CONTEXT_FILES_ENABLED",
    "RAG_PDF_METHOD": "RAG_FILE_TYPES~pdf",
    "RAG_PDF_PAGE_CHECK_ENABLED": "RAG_FILE_TYPES~pdf",
    "RAG_PDF_PAGE_CHECK_METHOD": "RAG_PDF_PAGE_CHECK_ENABLED",
    "RAG_PDF_PAGE_MIN_TOKENS": "RAG_PDF_PAGE_CHECK_ENABLED",
    "RAG_IMAGE_METHOD": "RAG_FILE_TYPES~png | RAG_FILE_TYPES~jpg",
    "RAG_OFFICE_METHOD": OFFICE,
    "RAG_PER_CALL_METHODS": "RAG_INGESTION_ENABLED",
    **dict.fromkeys(("RAG_VISION_MODEL", "RAG_VISION_URL", "RAG_VISION_KEY"), reads_with("llm")),
    "RAG_EXTRACTION_PROMPT": f"{reads_with('llm')} | {reads_with('vlm')}",
    "RAG_TESSERACT_LANGUAGES": reads_with("tesseract"),
    "RAG_SPLIT_METHOD": "RAG_INGESTION_ENABLED",
    "RAG_SPLIT_SIZE": " | ".join(f"RAG_SPLIT_METHOD={method}" for method in SPLITTERS),
    # Passages split by meaning do not overlap.
    "RAG_SPLIT_OVERLAP": " | ".join(f"RAG_SPLIT_METHOD={m}" for m in SPLITTERS if m != "semantic"),
    "RAG_SPLIT_SEPARATOR": "RAG_SPLIT_METHOD=separator",
    "RAG_SPLIT_TOKENIZER": "RAG_SPLIT_METHOD=token",
    "RAG_DOWNLOAD_HOSTS": "RAG_INGESTION_ENABLED",
    "RAG_FIELDS_FILE": "RAG_SEARCH_ENABLED",
    **dict.fromkeys(("RAG_AI_MODEL", "RAG_AI_URL", "RAG_AI_KEY"), "RAG_AI_ENABLED"),
    **dict.fromkeys(
        ("RAG_AI_TEMPERATURE", "RAG_AI_MAX_TOKENS", "RAG_CUT_OFF_ANSWERS", "RAG_REQUIRE_SOURCES"),
        "RAG_AI_ENABLED",
    ),
    **dict.fromkeys(("RAG_BACKUP_MODEL", "RAG_BACKUP_URL", "RAG_BACKUP_KEY"), "RAG_BACKUP_ENABLED"),
    **dict.fromkeys(("RAG_CHECK_MODEL", "RAG_CHECK_URL", "RAG_CHECK_KEY"), CHECKS),
    **dict.fromkeys(
        ("RAG_ESCALATION_ATTEMPTS", "RAG_ESCALATION_MODEL", "RAG_ESCALATION_URL", "RAG_ESCALATION_KEY"),
        "RAG_ESCALATION_ENABLED",
    ),
    "RAG_ANSWER_CHECK_METHOD": "RAG_ANSWER_CHECK_ENABLED",
    **dict.fromkeys(("RAG_PLANNING_MODEL", "RAG_PLANNING_URL", "RAG_PLANNING_KEY"), "RAG_PLANNING_ENABLED"),
    **dict.fromkeys(
        ("RAG_ROUTES_FILE", "RAG_ROUTER_MODEL", "RAG_ROUTER_URL", "RAG_ROUTER_KEY"),
        "RAG_QUESTION_ROUTING_ENABLED",
    ),
    "RAG_PLANNING_MAX_STEPS": "RAG_PLANNING_STEPS_ENABLED",
    "RAG_JSON_SCHEMA_FILE": "RAG_JSON_ANSWER_ENABLED",
    "RAG_BLOCKED_MESSAGE": "RAG_GUARDRAILS_ENABLED",
    "RAG_HIDE_PERSONAL_DATA": "RAG_GUARDRAILS_ENABLED",
    "RAG_TOPIC_PROMPT": "RAG_TOPIC_CHECK_ENABLED",
    "RAG_INJECTION_PROMPT": "RAG_INJECTION_CHECK_ENABLED",
    "RAG_CONTENT_SAFETY_PROMPT": "RAG_CONTENT_SAFETY_ENABLED",
    **{
        f"RAG_OWN_RULE_{number}_{part}": f"RAG_OWN_RULE_{number}_ENABLED"
        for number in (1, 2, 3)
        for part in ("PROMPT", "CHECKS")
    },
    "RAG_GUARDRAIL_STAGES": "RAG_GUARDRAILS_ENABLED",
    "RAG_PERSONAL_DATA_CHECKS": " | ".join(
        f"RAG_HIDE_PERSONAL_DATA~{kind}" for kind in ("email", "phone", "card", "iban")
    ),
    "RAG_INJECTION_CHECKS": "RAG_INJECTION_CHECK_ENABLED",
    "RAG_CONTENT_SAFETY_CHECKS": "RAG_CONTENT_SAFETY_ENABLED",
    "RAG_PATTERN_CHECKS": "RAG_BLOCK_PATTERN | RAG_REDACT_PATTERN",
    "RAG_BLOCK_PATTERN": "RAG_GUARDRAILS_ENABLED",
    "RAG_REDACT_PATTERN": "RAG_GUARDRAILS_ENABLED",
    "RAG_CHAT_SECONDS": "RAG_CHAT_ENABLED",
    "RAG_CHAT_SCOPE_FIELDS": "RAG_CHAT_ENABLED",
    "RAG_MARIADB_URL": "RAG_MARIADB_ENABLED",
    "RAG_MYSQL_URL": "RAG_MYSQL_ENABLED",
    "RAG_BUSINESS_POSTGRES_URL": "RAG_BUSINESS_POSTGRES_ENABLED",
    "RAG_QUERIES_FILE": BUSINESS,
    "RAG_SQL_MODE": ASKING,
    **dict.fromkeys(("RAG_SQL_RULES", "RAG_SQL_MODEL", "RAG_SQL_URL", "RAG_SQL_KEY"), WRITING),
    **dict.fromkeys(("RAG_SQL_MAX_ROWS", "RAG_SQL_SECONDS", "RAG_SQL_REPAIRS"), WRITING),
    "RAG_AI_CHOOSES_QUERIES": BUSINESS,
    "RAG_DATA_SUMMARY_ENABLED": BUSINESS,
    "RAG_DATABASE_IMPORT_ENABLED": BUSINESS,
    **dict.fromkeys(("RAG_API_KEY", "RAG_API_HOST", "RAG_API_PORT", "RAG_API_SCOPE"), "RAG_API_ENABLED"),
    "RAG_CHAT_PAGE_PORT": "RAG_CHAT_PAGE_ENABLED",
    "RAG_API_DOCUMENTS_FOLDER": "RAG_API_DOCUMENTS_ENABLED",
}
# Must be filled in when they are shown, besides the `requires` of a switch.
REQUIRED = (
    "RAG_POSTGRES_URL",
    "RAG_SEARCH_MARIADB_URL",
    "RAG_ELASTICSEARCH_URL",
    "RAG_QDRANT_URL",
    "RAG_VISION_MODEL",
    "RAG_SPLIT_SEPARATOR",
    "RAG_SPLIT_TOKENIZER",
)
# Filled in when a switch that requires them is turned on. The download contains these files.
SUGGESTED = {
    "RAG_FIELDS_FILE": FIELDS_FILE,
    "RAG_JSON_SCHEMA_FILE": "examples/schemas/answer.json",
}
# What to install, as pip extras. check.extras() says the same for a loaded configuration.
EXTRAS = (
    ("llm", "RAG_AI_ENABLED | RAG_EMBEDDING_PROVIDER=api | " + reads_with("llm")),
    ("elasticsearch", "RAG_SEARCH_DATABASE=elasticsearch"),
    ("qdrant", "RAG_SEARCH_DATABASE=qdrant"),
    ("postgres", "RAG_SEARCH_DATABASE=postgresql & RAG_EMBEDDING_ENABLED"),
    ("local-models", "RAG_EMBEDDING_PROVIDER=local | RAG_RERANKING_ENABLED"),
    ("mysql", "RAG_SEARCH_DATABASE=mariadb | RAG_MARIADB_ENABLED | RAG_MYSQL_ENABLED"),
    ("sql", WRITING),
    ("api", "RAG_API_ENABLED | RAG_CHAT_PAGE_ENABLED"),
    ("structured", "RAG_JSON_ANSWER_ENABLED"),
    ("files", f"RAG_FILE_TYPES~pdf | RAG_FILE_TYPES~png | RAG_FILE_TYPES~jpg | {OFFICE}"),
    (
        "documents",
        "RAG_PDF_METHOD=docling | RAG_OFFICE_METHOD=docling | RAG_PER_CALL_METHODS~docling",
    ),
    ("tokenizers", "RAG_SPLIT_METHOD=token"),
    ("ocr", reads_with("ocr")),
    ("tesseract", reads_with("tesseract")),
    ("vision", reads_with("vlm")),
)


def limits(path: str) -> dict[str, float]:
    """The smallest and largest value the configuration accepts."""
    model: Any = Config
    *parents, last = path.split(".")
    for key in parents:
        model = model.model_fields[key].annotation
        if not (isinstance(model, type) and issubclass(model, BaseModel)):
            return {}
    found = {}
    for rule in model.model_fields[last].metadata:
        for name in ("ge", "gt", "le"):
            if getattr(rule, name, None) is not None:
                found["max" if name == "le" else "min"] = getattr(rule, name)
    return found


def describe(setting: Setting) -> dict[str, Any]:
    entry = {
        "name": setting.name,
        "file": setting.file,
        "key": setting.key,
        "group": setting.group,
        "label": setting.label,
        "kind": setting.kind,
        "default": ",".join(setting.default) if isinstance(setting.default, list) else setting.default,
        "choices": setting.choices,
        "needs": setting.needs,
        "requires": setting.requires,
        "when": WHEN.get(setting.name),
        "main": setting.name in MAIN,
        "suggested": SUGGESTED.get(setting.name),
        "start": setting.name == "RAG_AI_ENABLED",  # most people want answers, so the page starts with them
    }
    if setting.kind in ("integer", "number") and setting.path:
        entry.update(limits(setting.path))
    return {
        key: value
        for key, value in entry.items()
        if value not in (None, (), False) or value is False and key == "default"
    }


def render_page() -> str:
    data = {
        "version": __version__,
        "settings": [describe(setting) for setting in SETTINGS],
        "groups": GROUPS,
        "required": REQUIRED,
        "extras": EXTRAS,
        "earlier": EARLIER,
    }
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = TEMPLATE.read_text(encoding="utf-8")
    assert page.count(MARK) == 1
    return page.replace(MARK, text)
