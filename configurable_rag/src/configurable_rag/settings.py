"""Every setting in one list. Secrets belong in .env, everything else in the files of the folder config/.

RAG_TOPIC_PROMPT is `topic_prompt` in config/guardrails.yaml: the same name in small letters, without RAG_. Every
setting can also be a variable, which then wins. The loader and the templates both come from SETTINGS.
Each switch maps to one `enabled` value of the configuration; anything finer stays available in rag.yaml.
"""

from __future__ import annotations

import copy
import json
import os
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal, get_args

from .config import METHODS, Place, SplitMethod, read_yaml
from .errors import ConfigurationError
from .extraction import DEFAULT_PROMPT
from .guardrails import CONTENT, INJECTION

Kind = Literal["switch", "choice", "text", "secret", "integer", "number", "list", "prompt"]


@dataclass(frozen=True)
class Setting:
    name: str
    group: str
    label: str
    kind: Kind = "text"
    default: Any = None  # used when there is no rag.yaml; None means "not set"
    path: str = ""  # where the value goes in the configuration
    choices: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()  # switches that must be on
    requires: tuple[str, ...] = ()  # settings that must be filled in when this one is on

    @property
    def key(self) -> str:
        return self.name.removeprefix("RAG_").lower()

    @property
    def file(self) -> str:
        """Where the setting is written."""
        return ".env" if self.kind == "secret" else f"{FOLDER}/{FILES_BY_GROUP[self.group]}.yaml"


def switch(name: str, group: str, label: str, path: str = "", default: bool = False, **more: Any) -> Setting:
    return Setting(name, group, label, "switch", default, path, **more)


def model(prefix: str, group: str, label: str) -> tuple[Setting, ...]:
    return (
        Setting(f"{prefix}_MODEL", group, f"{label}, for example openai/your-model"),
        Setting(f"{prefix}_URL", group, "Address, only for a self-hosted or compatible server"),
        Setting(f"{prefix}_KEY", group, "Key", "secret"),
    )


def looks_at(name: str, label: str, path: str, default: str = "question,documents,answer") -> Setting:
    return Setting(name, SAFETY, label, "list", default, path, get_args(Place))


def own_rule(number: int) -> tuple[Setting, ...]:
    prefix, path = f"RAG_OWN_RULE_{number}", f"guardrails.custom.rule_{number}"
    return (
        switch(
            f"{prefix}_ENABLED",
            SAFETY,
            f"Your own rule {number}, judged by the AI",
            f"{path}.enabled",
            needs=("RAG_GUARDRAILS_ENABLED", "RAG_AI_ENABLED"),
            requires=(f"{prefix}_PROMPT",),
        ),
        Setting(f"{prefix}_PROMPT", SAFETY, "The rule, in your own words", "prompt", path=f"{path}.prompt"),
        Setting(
            f"{prefix}_CHECKS",
            SAFETY,
            "What the rule looks at",
            "list",
            "question,answer",
            f"{path}.applies_to",
            STAGES,
        ),
    )


# Who judges the results of a search: the name in the settings and the scoring method.
JUDGES = {"reranker": "reranker", "ai": "llm_relevance", "similarity": "similarity", "keyword": "raw"}

REQUIRED, CONTEXT = "PostgreSQL (required)", "A few files, without search"
SEARCH, FILES = "Document search", "Reading files"
AI, QUALITY, SAFETY = "AI model", "Answer quality", "Guardrails"
CHAT, DATA, OPERATIONS = "Chat", "Business data", "Running it"
# The order on the setup page: first the three places that answers can come from.
GROUPS = (REQUIRED, DATA, CONTEXT, SEARCH, FILES, AI, QUALITY, SAFETY, CHAT, OPERATIONS)

FOLDER = "config"
FILES_BY_GROUP = {
    REQUIRED: "tracking",
    DATA: "sql",
    CONTEXT: "context",
    SEARCH: "search",
    FILES: "ingestion",
    AI: "model",
    QUALITY: "quality",
    SAFETY: "guardrails",
    CHAT: "chat",
    OPERATIONS: "service",
}
QUERIES_FILE, OLD_QUERIES_FILE = f"{FOLDER}/queries.yaml", "queries.yaml"
FIELDS_FILE = f"{FOLDER}/fields.yaml"
ROUTES_FILE = f"{FOLDER}/routes.yaml"
# Used when there is no routes file. examples/starter/config/routes.yaml has the same ones, to edit.
DEFAULT_ROUTES: dict[str, Any] = {
    "live_data": {
        "description": "Only the current state, a number or a list from the business database is needed",
        "examples": ["What is the status of RFQ-118?", "How many orders are open?"],
        "use": ["sql"],
    },
    "documents": {
        "description": "The answer is in our documents, such as a policy, contract, manual or specification",
        "examples": ["What does our travel policy say about hotels?"],
        "use": ["documents", "files"],
    },
    "general_knowledge": {
        "description": "The meaning of a general term or concept, the same in every company",
        "examples": ["What is a PO?", "What is the difference between an RFQ and an RFP?"],
        "use": ["model"],
        "note": "This answer comes from the AI model's general knowledge, not from your own sources.",
    },
    "complex": {
        "description": "Needs several steps or sources: comparing, combining figures with documents, or checking "
        "a product against requirements",
        "examples": ["Which open RFQs ask for something that our standard contract does not cover?"],
        "use": ["sql", "documents", "files"],
        "plan": True,
    },
}
STAGES = get_args(Place)

SETTINGS: tuple[Setting, ...] = (
    Setting("RAG_POSTGRES_URL", REQUIRED, "postgresql://user:password@host:5432/database", "secret"),
    Setting(
        "RAG_TABLE_PREFIX",
        REQUIRED,
        "Use another one for each application in a shared database",
        default="rag",
    ),
    Setting("RAG_HISTORY_DAYS", REQUIRED, "Days to keep records", "integer", 365, "tracking.retention_days"),
    Setting(
        "RAG_SAVE_TEXT",
        REQUIRED,
        "Keep questions and answers, not only numbers",
        "switch",
        True,
        "tracking.store_text",
    ),
    Setting(
        "RAG_RESUME_HOURS",
        REQUIRED,
        "Hours in which a stopped request can continue; 0 is off",
        "integer",
        1,
        "tracking.resume_hours",
    ),
    switch(
        "RAG_CONTEXT_FILES_ENABLED",
        CONTEXT,
        "Give the AI a few files whole with every question. Needs no search and no ingestion",
        "context_files.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    Setting(
        "RAG_CONTEXT_FOLDER",
        CONTEXT,
        "Folder with the files. rag convert turns them into Markdown",
        default="context",
        path="context_files.folder",
    ),
    Setting(
        "RAG_CONTEXT_MAX_CHARS",
        CONTEXT,
        "Most characters in all these files together",
        "integer",
        60000,
        "context_files.max_chars",
    ),
    switch(
        "RAG_SEARCH_ENABLED",
        SEARCH,
        "Search in many or long documents, which are ingested first",
        "storage.enabled",
    ),
    Setting(
        "RAG_SEARCH_DATABASE",
        SEARCH,
        "Where documents are stored",
        "choice",
        "postgresql",
        choices=("postgresql", "mariadb", "elasticsearch", "qdrant", "sqlite"),
        needs=("RAG_SEARCH_ENABLED",),
    ),
    Setting(
        "RAG_SEARCH_MARIADB_URL",
        SEARCH,
        "MariaDB 11.8 or later: mysql://user:password@host:3306/database",
        "secret",
    ),
    Setting("RAG_ELASTICSEARCH_URL", SEARCH, "Elasticsearch address", "secret"),
    Setting("RAG_ELASTICSEARCH_KEY", SEARCH, "Elasticsearch API key, if it needs one", "secret"),
    Setting("RAG_QDRANT_URL", SEARCH, "Qdrant address", "secret"),
    Setting("RAG_QDRANT_KEY", SEARCH, "Qdrant API key, if it needs one", "secret"),
    Setting(
        "RAG_SEARCH_METHOD",
        SEARCH,
        "keyword, or vector and hybrid with embeddings. Empty: hybrid when embeddings are on",
        "choice",
        path="retrieval.strategy",
        choices=("keyword", "vector", "hybrid"),
    ),
    Setting("RAG_SEARCH_RESULTS", SEARCH, "Passages given to the AI", "integer", 5, "retrieval.top_k"),
    Setting(
        "RAG_VECTOR_INDEX",
        SEARCH,
        "PostgreSQL and MariaDB: hnsw is faster, exact never misses",
        "choice",
        "hnsw",
        "storage.vector_index",
        ("hnsw", "exact"),
    ),
    switch(
        "RAG_EMBEDDING_ENABLED",
        SEARCH,
        "Search by meaning as well as words",
        "embeddings.enabled",
        needs=("RAG_SEARCH_ENABLED",),
        requires=("RAG_EMBEDDING_MODEL", "RAG_EMBEDDING_DIMENSIONS"),
    ),
    Setting(
        "RAG_EMBEDDING_PROVIDER",
        SEARCH,
        "api, or local to run the model on this computer",
        "choice",
        "api",
        choices=("api", "local"),
    ),
    *model("RAG_EMBEDDING", SEARCH, "Embedding model"),
    Setting(
        "RAG_EMBEDDING_DIMENSIONS",
        SEARCH,
        "Length of the model's vectors",
        "integer",
        path="embeddings.dimensions",
    ),
    switch(
        "RAG_ACCESS_ENABLED",
        SEARCH,
        "Show each document only to the people it is for. Every document then needs a list of their names, and "
        "every question the name of the person who asks",
        "access.enabled",
        needs=("RAG_SEARCH_ENABLED",),
    ),
    Setting(
        "RAG_ACCESS_PEOPLE_FIELD",
        SEARCH,
        "Document field with the names of the people who may see it. The name * is everyone",
        default="allowed_people",
        path="access.people_field",
    ),
    Setting(
        "RAG_ACCESS_USER",
        SEARCH,
        "Trusted value from your application that names the person who asks",
        default="user_id",
        path="access.user",
    ),
    Setting(
        "RAG_ACCESS_RECORD_FIELD",
        SEARCH,
        "Document field with the number of the record it belongs to, such as rfq_id",
        path="access.record_field",
    ),
    Setting(
        "RAG_ACCESS_RECORD_PATTERN",
        SEARCH,
        "What such a number looks like in a question, as a regular expression, such as RFQ-[0-9]+. A question about "
        "a record that the person may not see is then refused before the search",
        path="access.record_pattern",
    ),
    switch(
        "RAG_RERANKING_ENABLED",
        SEARCH,
        "Sort results again with a local model",
        "reranking.enabled",
        needs=("RAG_SEARCH_ENABLED",),
        requires=("RAG_RERANKING_MODEL",),
    ),
    Setting("RAG_RERANKING_MODEL", SEARCH, "Cross-encoder model name", path="reranking.model"),
    switch(
        "RAG_QUERY_REWRITE_ENABLED",
        SEARCH,
        "Search again in other words when nothing is found, or nothing reaches the lowest score",
        "retrieval.recovery.enabled",
        needs=("RAG_SEARCH_ENABLED", "RAG_AI_ENABLED"),
    ),
    Setting(
        "RAG_QUERY_REWRITE_ATTEMPTS",
        SEARCH,
        "How often to search again, 1 to 3. Each time costs a model call, and one more if the AI scores results",
        "integer",
        1,
        "retrieval.recovery.max_attempts",
    ),
    switch(
        "RAG_RELEVANCE_SCORING_ENABLED",
        SEARCH,
        "Judge how well each result fits the question, and put the best first",
        "retrieval_scoring.enabled",
        needs=("RAG_SEARCH_ENABLED",),
    ),
    Setting(
        "RAG_RELEVANCE_METHOD",
        SEARCH,
        "Who judges. reranker: the local model of reranking_model; ai: the AI model, with one more call for each "
        "search; similarity: closeness in meaning, with your embedding model; keyword: the score of the keyword "
        "search, such as BM25, which has no fixed scale",
        "choice",
        "ai",
        choices=tuple(JUDGES),
    ),
    Setting(
        "RAG_RELEVANCE_MIN_SCORE",
        SEARCH,
        "Lowest score of a usable result, 0 to 1; start with 0.5 and try it on your own questions. For keyword it is "
        "a number on the scale of your search database. Empty: results are sorted, none is left out",
        "number",
        path="retrieval_scoring.threshold",
    ),
    switch(
        "RAG_PARENT_EXPANSION_ENABLED",
        SEARCH,
        "Give the AI the whole section around a result",
        "parent_expansion.enabled",
        needs=("RAG_SEARCH_ENABLED",),
    ),
    switch(
        "RAG_FRESHNESS_ENABLED",
        SEARCH,
        "Prefer the newest documents",
        "freshness.enabled",
        needs=("RAG_SEARCH_ENABLED",),
        requires=("RAG_FIELDS_FILE",),
    ),
    Setting(
        "RAG_FRESHNESS_FIELD",
        SEARCH,
        "Document field with the date",
        default="updated_at",
        path="freshness.timestamp_field",
    ),
    switch(
        "RAG_INGESTION_ENABLED",
        FILES,
        "Ingest documents: add, change and delete them in the search",
        "ingestion.enabled",
        True,
        needs=("RAG_SEARCH_ENABLED",),
    ),
    Setting(
        "RAG_FILE_TYPES",
        FILES,
        "File types to accept",
        "list",
        "txt,md",
        "ingestion.file_types",
        ("txt", "md", "pdf", "docx", "pptx", "html", "csv", "xlsx", "png", "jpg"),
    ),
    Setting(
        "RAG_PDF_METHOD",
        FILES,
        "How to read PDFs. pypdf is simple and fast, pdfplumber keeps tables, pdfium is the fastest, docling "
        "understands layout; for scans: ocr, tesseract, vlm (local vision model) or llm (AI model)",
        "choice",
        "pypdf",
        "ingestion.pdf_method",
        METHODS["pdf"],
    ),
    switch(
        "RAG_PDF_PAGE_CHECK_ENABLED",
        FILES,
        "Read PDF pages without usable text again with another method",
        "ingestion.page_routing.enabled",
    ),
    Setting(
        "RAG_PDF_PAGE_CHECK_METHOD",
        FILES,
        "The other method, for scanned pages",
        "choice",
        "ocr",
        choices=METHODS["image"],
    ),
    Setting(
        "RAG_PDF_PAGE_MIN_TOKENS",
        FILES,
        "Fewest tokens on a page. A page with fewer is read again with the other method. We recommend 25, about 100 "
        "letters: more than a stamp or page number on a scan, less than a page of text",
        "integer",
        25,
        "ingestion.min_page_tokens",
    ),
    Setting(
        "RAG_IMAGE_METHOD",
        FILES,
        "How to read png and jpg files",
        "choice",
        "ocr",
        "ingestion.image_method",
        METHODS["image"],
    ),
    Setting(
        "RAG_OFFICE_METHOD",
        FILES,
        "How to read docx, pptx, xlsx, html and csv: simple libraries, or docling",
        "choice",
        "simple",
        "ingestion.office_method",
        METHODS["office"],
    ),
    Setting(
        "RAG_PER_CALL_METHODS",
        FILES,
        "More methods that one call may ask for. The simple libraries are always allowed",
        "list",
        path="ingestion.per_call_methods",
        choices=("docling", "ocr", "tesseract", "vlm", "llm"),
    ),
    *model("RAG_VISION", FILES, "Model for the method llm; it must be able to read pictures"),
    Setting(
        "RAG_EXTRACTION_PROMPT",
        FILES,
        "What the methods llm and vlm should do with a page",
        "prompt",
        DEFAULT_PROMPT,
        "ingestion.extraction_prompt",
    ),
    Setting(
        "RAG_TESSERACT_LANGUAGES",
        FILES,
        "Languages for tesseract, such as eng+deu",
        default="eng",
        path="ingestion.tesseract_languages",
    ),
    Setting(
        "RAG_SPLIT_METHOD",
        FILES,
        "How to split documents into passages. recursive: paragraphs first, then sentences and words; fixed: "
        "equal length with overlap; sentence, paragraph; heading: sections; page; separator: at your own mark; "
        "token: counted in tokens; semantic: where the meaning changes; none: keep whole",
        "choice",
        "recursive",
        "ingestion.chunking.strategy",
        get_args(SplitMethod),
    ),
    Setting(
        "RAG_SPLIT_SIZE",
        FILES,
        "Longest passage, in characters; in tokens for token",
        "integer",
        1200,
        "ingestion.chunking.size",
    ),
    Setting(
        "RAG_SPLIT_OVERLAP",
        FILES,
        "How much of a passage the next one repeats",
        "integer",
        120,
        "ingestion.chunking.overlap",
    ),
    Setting(
        "RAG_SPLIT_SEPARATOR",
        FILES,
        "The mark to split at, for separator. \\n is a new line",
        path="ingestion.chunking.separator",
    ),
    Setting(
        "RAG_SPLIT_TOKENIZER",
        FILES,
        "Tokenizer on Hugging Face, for token",
        path="ingestion.chunking.tokenizer",
    ),
    Setting(
        "RAG_DOWNLOAD_HOSTS",
        FILES,
        "Servers that files may be downloaded from, such as files.example.com. Empty: no downloads",
        "list",
        path="ingestion.download_hosts",
    ),
    switch(
        "RAG_BULK_IMPORT_ENABLED",
        FILES,
        "Import many files from a list",
        "bulk_ingestion.enabled",
        needs=("RAG_INGESTION_ENABLED",),
    ),
    Setting("RAG_FIELDS_FILE", FILES, "File with your own document fields and access rules"),
    switch(
        "RAG_AI_ENABLED",
        AI,
        "Write answers. Empty: on when RAG_AI_MODEL is filled in",
        "generation.enabled",
        None,
        requires=("RAG_AI_MODEL",),
    ),
    *model("RAG_AI", AI, "Model"),
    Setting("RAG_AI_TEMPERATURE", AI, "0 to 2, or none for reasoning models that refuse it", default="0"),
    Setting("RAG_AI_MAX_TOKENS", AI, "Longest answer", "integer", 1024),
    Setting(
        "RAG_CUT_OFF_ANSWERS",
        AI,
        "An answer that reaches ai_max_tokens stops in the middle. warn: show it with a note; enforce: withhold it; "
        "ignore: show it as it is",
        "choice",
        "warn",
        "generation.cut_off_answers",
        ("enforce", "warn", "ignore"),
    ),
    switch(
        "RAG_REQUIRE_SOURCES",
        AI,
        "Withhold answers that name no source",
        "generation.require_citations",
        True,
    ),
    switch(
        "RAG_BACKUP_ENABLED",
        AI,
        "Use another model when the first is unavailable",
        "fallback.enabled",
        needs=("RAG_AI_ENABLED",),
        requires=("RAG_BACKUP_MODEL",),
    ),
    *model("RAG_BACKUP", AI, "Backup model"),
    switch(
        "RAG_RETRY_ENABLED", AI, "Try a failed model call again", "retry.enabled", needs=("RAG_AI_ENABLED",)
    ),
    switch(
        "RAG_ROUTING_ENABLED",
        AI,
        "Share calls between deployments listed in rag.yaml",
        "routing.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    Setting(
        "RAG_MAX_MODEL_CALLS",
        AI,
        "Most model calls for one question",
        "integer",
        24,
        "limits.max_total_model_calls",
    ),
    Setting(
        "RAG_REQUEST_SECONDS",
        AI,
        "Longest time for one question",
        "number",
        120,
        "limits.request_deadline_seconds",
    ),
    switch(
        "RAG_ANSWER_CHECK_ENABLED",
        QUALITY,
        "Check each answer before it is shown",
        "confidence.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    Setting(
        "RAG_ANSWER_CHECK_METHOD",
        QUALITY,
        "What is checked. claim_support: every statement against its sources, and that all parts of the question are "
        "answered; relevance: only that the answer is about the question, which is cheaper",
        "choice",
        "claim_support",
        "confidence.method",
        ("claim_support", "relevance"),
    ),
    *model("RAG_CHECK", QUALITY, "Model for the checks. Empty: the AI model"),
    switch(
        "RAG_ESCALATION_ENABLED",
        QUALITY,
        "Write the answer again when the check fails",
        "escalation.enabled",
        needs=("RAG_ANSWER_CHECK_ENABLED",),
    ),
    Setting(
        "RAG_ESCALATION_ATTEMPTS",
        QUALITY,
        "How often to write it again, 1 to 3. Each time costs two model calls",
        "integer",
        1,
        "escalation.max_attempts",
    ),
    *model("RAG_ESCALATION", QUALITY, "Stronger model for writing it again. Empty: the AI model"),
    switch(
        "RAG_PLANNING_ENABLED",
        QUALITY,
        "Plan before answering: split difficult questions into parts and choose where to look for each",
        "planning.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    *model("RAG_PLANNING", QUALITY, "Model that plans. Empty: the AI model"),
    switch(
        "RAG_PLANNING_STEPS_ENABLED",
        QUALITY,
        "Look up step by step: the planner reads each result before it plans the next lookup",
        "planning.step_by_step.enabled",
        needs=("RAG_PLANNING_ENABLED",),
    ),
    Setting(
        "RAG_PLANNING_MAX_STEPS",
        QUALITY,
        "Most steps for one question. Each step after the first is one more call to the planner",
        "integer",
        3,
        "planning.step_by_step.max_steps",
    ),
    switch(
        "RAG_QUESTION_ROUTING_ENABLED",
        QUALITY,
        "Send each kind of question down its own route, such as only SQL, only documents, or what the AI model knows",
        "question_routing.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    Setting("RAG_ROUTES_FILE", QUALITY, "File with your routes", default=ROUTES_FILE),
    *model("RAG_ROUTER", QUALITY, "Model that picks the route. Empty: the AI model"),
    switch(
        "RAG_EVIDENCE_CHECK_ENABLED",
        QUALITY,
        "Check that the results cover the question before answering",
        "evidence_check.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    switch(
        "RAG_FOLLOWUP_SEARCH_ENABLED",
        QUALITY,
        "Search again for what is missing",
        "followup_retrieval.enabled",
        needs=("RAG_EVIDENCE_CHECK_ENABLED", "RAG_SEARCH_ENABLED"),
    ),
    switch(
        "RAG_DOCUMENT_SUMMARY_ENABLED",
        QUALITY,
        "Shorten long passages before answering",
        "retrieved_text_summary.enabled",
        needs=("RAG_AI_ENABLED", "RAG_SEARCH_ENABLED"),
    ),
    switch(
        "RAG_JSON_ANSWER_ENABLED",
        QUALITY,
        "Answer in a fixed JSON format",
        "structured_output.enabled",
        needs=("RAG_AI_ENABLED",),
        requires=("RAG_JSON_SCHEMA_FILE",),
    ),
    Setting("RAG_JSON_SCHEMA_FILE", QUALITY, "JSON Schema file", path="structured_output.schema_file"),
    switch(
        "RAG_EVALUATION_ENABLED",
        QUALITY,
        "Score the system on your own questions",
        "evaluation.enabled",
        needs=("RAG_SEARCH_ENABLED",),
    ),
    switch("RAG_GUARDRAILS_ENABLED", SAFETY, "Use guardrails", "guardrails.enabled"),
    Setting(
        "RAG_GUARDRAIL_STAGES",
        SAFETY,
        "When guardrails run: on the question, on what was found or added (documents), on the written answer. "
        "A stage that is left out has no guardrails at all",
        "list",
        "question,documents,answer",
        "guardrails.stages",
        STAGES,
    ),
    Setting(
        "RAG_BLOCKED_MESSAGE",
        SAFETY,
        "What a person sees when a rule refuses the question or the answer",
        default="Sorry, I cannot help with that.",
        path="guardrails.message",
    ),
    Setting(
        "RAG_HIDE_PERSONAL_DATA",
        SAFETY,
        "Personal data to replace with [REDACTED] in questions, documents and answers",
        "list",
        path="guardrails.redact_types",
        choices=("email", "phone", "card", "iban"),
    ),
    looks_at("RAG_PERSONAL_DATA_CHECKS", "Where personal data is hidden", "guardrails.redact_types_apply_to"),
    switch(
        "RAG_TOPIC_CHECK_ENABLED",
        SAFETY,
        "Refuse questions about other topics",
        "guardrails.topic.enabled",
        needs=("RAG_GUARDRAILS_ENABLED", "RAG_AI_ENABLED"),
        requires=("RAG_TOPIC_PROMPT",),
    ),
    Setting(
        "RAG_TOPIC_PROMPT",
        SAFETY,
        "What questions may be about, in your own words",
        "prompt",
        path="guardrails.topic.prompt",
    ),
    switch(
        "RAG_INJECTION_CHECK_ENABLED",
        SAFETY,
        "Let the AI look for hidden instructions",
        "guardrails.injection_detection.enabled",
        needs=("RAG_GUARDRAILS_ENABLED", "RAG_AI_ENABLED"),
    ),
    Setting(
        "RAG_INJECTION_PROMPT",
        SAFETY,
        "What counts as a hidden instruction",
        "prompt",
        INJECTION,
        "guardrails.injection_detection.prompt",
    ),
    looks_at(
        "RAG_INJECTION_CHECKS",
        "Where hidden instructions are looked for",
        "guardrails.injection_detection.applies_to",
        "question,documents",
    ),
    switch(
        "RAG_CONTENT_SAFETY_ENABLED",
        SAFETY,
        "Let the AI look for unsafe content",
        "guardrails.content_safety.enabled",
        needs=("RAG_GUARDRAILS_ENABLED", "RAG_AI_ENABLED"),
    ),
    Setting(
        "RAG_CONTENT_SAFETY_PROMPT",
        SAFETY,
        "What counts as unsafe content",
        "prompt",
        CONTENT,
        "guardrails.content_safety.prompt",
    ),
    looks_at(
        "RAG_CONTENT_SAFETY_CHECKS",
        "Where unsafe content is looked for",
        "guardrails.content_safety.applies_to",
    ),
    *own_rule(1),
    *own_rule(2),
    *own_rule(3),
    Setting("RAG_BLOCK_PATTERN", SAFETY, "Refuse text matching this regular expression"),
    Setting("RAG_REDACT_PATTERN", SAFETY, "Hide text matching this regular expression"),
    looks_at("RAG_PATTERN_CHECKS", "Where the two patterns are used", "guardrails.patterns_apply_to"),
    switch(
        "RAG_CHAT_ENABLED",
        CHAT,
        "Understand follow-up questions",
        "sessions.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    Setting(
        "RAG_CHAT_SECONDS",
        CHAT,
        "Seconds a chat is remembered after the last question",
        "integer",
        3600,
        "sessions.ttl_seconds",
    ),
    Setting(
        "RAG_CHAT_SCOPE_FIELDS",
        CHAT,
        "Trusted values that separate one person's chats from another's",
        "list",
        "user_id",
        "sessions.scope_fields",
    ),
    switch(
        "RAG_CHAT_SUMMARY_ENABLED",
        CHAT,
        "Summarise older turns instead of dropping them",
        "sessions.summarisation.enabled",
        needs=("RAG_CHAT_ENABLED",),
    ),
    switch("RAG_MARIADB_ENABLED", DATA, "Read live data from MariaDB", requires=("RAG_MARIADB_URL",)),
    Setting("RAG_MARIADB_URL", DATA, "mysql://user:password@host:3306/database", "secret"),
    switch("RAG_MYSQL_ENABLED", DATA, "Read live data from MySQL", requires=("RAG_MYSQL_URL",)),
    Setting("RAG_MYSQL_URL", DATA, "mysql://user:password@host:3306/database", "secret"),
    switch(
        "RAG_BUSINESS_POSTGRES_ENABLED",
        DATA,
        "Read live data from a PostgreSQL database",
        requires=("RAG_BUSINESS_POSTGRES_URL",),
    ),
    Setting("RAG_BUSINESS_POSTGRES_URL", DATA, "postgresql://user:password@host:5432/database", "secret"),
    Setting(
        "RAG_SQL_MODE",
        DATA,
        "Which SQL answers questions. approved: only the queries you wrote; ai: only SQL that the AI writes, by your "
        "rules; both: your queries first, and the AI writes the rest",
        "choice",
        "approved",
        "live_data.mode",
        ("approved", "ai", "both"),
    ),
    Setting(
        "RAG_QUERIES_FILE",
        DATA,
        "File with your queries, and with the tables that the AI may read",
        default=QUERIES_FILE,
    ),
    Setting(
        "RAG_SQL_RULES",
        DATA,
        "Rules for the SQL that the AI writes, in your own words",
        "prompt",
        path="live_data.written.rules",
    ),
    *model("RAG_SQL", DATA, "Model that writes SQL. Empty: the AI model"),
    Setting(
        "RAG_SQL_MAX_ROWS",
        DATA,
        "Most rows from one AI-written query",
        "integer",
        100,
        "live_data.written.max_rows",
    ),
    Setting(
        "RAG_SQL_SECONDS",
        DATA,
        "Longest time for one AI-written query",
        "integer",
        10,
        "live_data.written.timeout_seconds",
    ),
    Setting(
        "RAG_SQL_REPAIRS",
        DATA,
        "How often the AI may correct a query that does not work",
        "integer",
        1,
        "live_data.written.repairs",
    ),
    switch(
        "RAG_AI_CHOOSES_QUERIES",
        DATA,
        "Let the AI decide which data a question needs. Empty: on when an AI model is on and planning is off",
        "live_data.auto_route",
        None,
        needs=("RAG_AI_ENABLED",),
    ),
    switch(
        "RAG_DATA_SUMMARY_ENABLED",
        DATA,
        "Keep only the rows that matter from long results",
        "tool_result_summary.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    switch(
        "RAG_DATABASE_IMPORT_ENABLED",
        DATA,
        "Copy query results into the document search",
        "db_ingestion.enabled",
        needs=("RAG_INGESTION_ENABLED",),
    ),
    switch("RAG_METRICS_ENABLED", OPERATIONS, "Show usage totals", "monitoring.enabled"),
    switch(
        "RAG_FEEDBACK_ENABLED",
        OPERATIONS,
        "Collect ratings and corrections",
        "feedback.enabled",
        needs=("RAG_SAVE_TEXT",),
    ),
    switch(
        "RAG_CHAT_PAGE_ENABLED",
        OPERATIONS,
        "A chat page to try it on this computer: rag chat. Other computers cannot open it",
        "chat_page.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    Setting("RAG_CHAT_PAGE_PORT", OPERATIONS, "Port of the chat page", "integer", 8001, "chat_page.port"),
    switch(
        "RAG_STREAMING_ENABLED",
        OPERATIONS,
        "Show each step while a question is answered, and the answer word by word where no check has to read it "
        "first",
        "streaming.enabled",
        needs=("RAG_AI_ENABLED",),
    ),
    switch(
        "RAG_STREAMING_BEFORE_SOURCE_CHECK",
        OPERATIONS,
        "Show the words before the check that the answer names its sources. An answer that fails is taken back",
        "streaming.before_source_check",
        needs=("RAG_STREAMING_ENABLED",),
    ),
    switch("RAG_API_ENABLED", OPERATIONS, "Offer an HTTP API", "api.enabled", requires=("RAG_API_KEY",)),
    Setting("RAG_API_KEY", OPERATIONS, "A long random password that API callers must send", "secret"),
    switch(
        "RAG_API_DOCUMENTS_ENABLED",
        OPERATIONS,
        "Let API callers add and delete documents",
        "api.documents.enabled",
        needs=("RAG_API_ENABLED", "RAG_INGESTION_ENABLED"),
    ),
    Setting(
        "RAG_API_DOCUMENTS_FOLDER",
        OPERATIONS,
        "Folder on the server. A path in an API call must stay inside it",
        default="documents",
        path="api.documents.folder",
    ),
    Setting(
        "RAG_API_HOST", OPERATIONS, "0.0.0.0 accepts other computers", default="127.0.0.1", path="api.host"
    ),
    Setting("RAG_API_PORT", OPERATIONS, "Port", "integer", 8000, "api.port"),
    Setting(
        "RAG_API_SCOPE",
        OPERATIONS,
        "Trusted values for every API request, as name=value",
        "list",
        "user_id=api",
    ),
    switch(
        "RAG_API_PARALLEL_ENABLED",
        OPERATIONS,
        "Keep connections open between API requests",
        "api.concurrency.enabled",
        needs=("RAG_API_ENABLED",),
    ),
)
# Names of earlier versions, with their values. They keep working.
EARLIER = {
    "RAG_PDF_MODE": (
        "RAG_PDF_METHOD",
        {"native": "docling", "ocr": "ocr", "vlm": "vlm", "remote": "llm"},
    )
}
BY_NAME = {setting.name: setting for setting in SETTINGS}
SOURCES = {
    "mariadb": ("RAG_MARIADB", "mysql"),
    "mysql": ("RAG_MYSQL", "mysql"),
    "postgresql": ("RAG_BUSINESS_POSTGRES", "postgresql"),
}
MODELS = {
    "ai": "RAG_AI",
    "check": "RAG_CHECK",
    "strong": "RAG_ESCALATION",
    "backup": "RAG_BACKUP",
    "embedding": "RAG_EMBEDDING",
    "vision": "RAG_VISION",
    "sql": "RAG_SQL",
    "planner": "RAG_PLANNING",
    "router": "RAG_ROUTER",
}


def get(data: dict[str, Any], path: str) -> Any:
    for key in path.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(key)  # type: ignore[assignment]
    return data


def put(data: dict[str, Any], path: str, value: Any) -> None:
    *parents, last = path.split(".")
    for key in parents:
        if not isinstance(data.get(key), dict):
            data[key] = {}
        data = data[key]
    data[last] = value


def parse(setting: Setting, raw: str) -> Any:
    """The value never appears in the message: it could be a password in the wrong place."""
    if setting.kind == "switch":
        words = {
            "true": True,
            "yes": True,
            "on": True,
            "1": True,
            "false": False,
            "no": False,
            "off": False,
            "0": False,
        }
        if raw.lower() not in words:
            raise ValueError(f"{setting.name} must be true or false")
        return words[raw.lower()]
    if setting.kind == "choice":
        if raw.lower() not in setting.choices:
            raise ValueError(f"{setting.name} must be one of: {', '.join(setting.choices)}")
        return raw.lower()
    if setting.kind == "list":
        parts = [part.strip() for part in raw.split(",") if part.strip()]
        if setting.choices and not {part.lower() for part in parts} <= set(setting.choices):
            raise ValueError(f"{setting.name} may contain only: {', '.join(setting.choices)}")
        return [part.lower() for part in parts] if setting.choices else parts
    if setting.kind in ("integer", "number"):
        try:
            return int(raw) if setting.kind == "integer" else float(raw)
        except ValueError:
            raise ValueError(f"{setting.name} must be a number") from None
    return raw


def default_of(setting: Setting) -> Any:
    listed = setting.kind == "list" and setting.default is not None
    return parse(setting, setting.default) if listed else setting.default


# Loading the files

_loaded: dict[str, str] = {}


def load_env_file(folder: Path) -> dict[str, str]:
    """Read folder/.env into the environment. Variables that are already set win, as with Docker."""
    # Forget an earlier folder, so its database is never used for this one.
    for name, value in _loaded.items():
        if os.environ.get(name) == value:
            del os.environ[name]
    _loaded.clear()
    path = folder / ".env"
    if not path.is_file():
        for wrong in (".env.txt", "env.txt", "env"):
            if (folder / wrong).is_file():
                raise ConfigurationError(
                    f"Rename {wrong} to .env (the name starts with a dot and has no ending)"
                )
        return {}
    from dotenv import dotenv_values

    try:
        # No interpolation: a "$" in a password is a "$".
        values = dotenv_values(path, interpolate=False, encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ConfigurationError("Cannot read .env; save it as UTF-8 text") from exc
    found = {name: value.strip() for name, value in values.items() if value and value.strip()}
    for name, value in found.items():
        if not os.environ.get(name):
            os.environ[name] = _loaded[name] = value
    return {name: value or "" for name, value in values.items()}


def merge(data: dict[str, Any], more: dict[str, Any]) -> None:
    for key, value in more.items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            merge(data[key], value)
        else:
            data[key] = value


def _as_text(setting: Setting, value: Any) -> str:
    """A YAML value in the form that a variable has. The value never appears in a message."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if setting.kind == "list" and isinstance(value, dict):  # name: value, as for service.yaml
        value = [f"{key}={item}" for key, item in value.items()]
    if setting.kind == "list" and value == [] and setting.default:
        # Read as "not filled in" it would mean the default, which is the opposite.
        raise ConfigurationError(
            f"{setting.file}: {setting.key} needs at least one value; switch the part off instead"
        )
    if setting.kind == "list" and isinstance(value, list):
        if any(isinstance(item, (dict, list)) or "," in str(item) for item in value):
            raise ConfigurationError(f"{setting.file}: {setting.key} must be a simple list")
        return ",".join(str(item) for item in value)
    if isinstance(value, (dict, list)):
        raise ConfigurationError(f"{setting.file}: {setting.key} must be a single value")
    return str(value).strip()


def load_config_files(folder: Path) -> tuple[dict[str, str], dict[str, Any]]:
    """The settings in config/*.yaml under the names of their variables, and what is under `advanced`."""
    found: dict[str, str] = {}
    advanced: dict[str, Any] = {}
    problems: list[str] = []
    keys = {setting.key: setting for setting in SETTINGS}
    known = {f"{FOLDER}/{name}.yaml" for name in FILES_BY_GROUP.values()}
    paths = sorted(path for path in (folder / FOLDER).glob("*.y*ml") if path.is_file())
    for path in paths:
        name = f"{FOLDER}/{path.name}"
        if name not in known or not path.read_text(encoding="utf-8-sig").strip():
            continue
        for key, value in read_yaml(path, empty=True).items():
            setting = keys.get(key)
            if key == "advanced" and isinstance(value, dict | None):
                merge(advanced, value or {})
            elif setting is None:
                problems.append(f"Unknown setting in {name}: {key}")
            elif setting.kind == "secret":
                problems.append(f"{key} in {name} is a secret: write it in .env as {setting.name}")
            elif setting.file != name:
                problems.append(f"{key} belongs in {setting.file}, not in {name}")
            elif text := _as_text(setting, value):
                found[setting.name] = text
    # A misspelled file would otherwise switch its guardrails off without a word.
    own = {QUERIES_FILE, FIELDS_FILE, ROUTES_FILE}
    for setting_name in ("RAG_QUERIES_FILE", "RAG_FIELDS_FILE", "RAG_ROUTES_FILE"):
        own.add(os.environ.get(setting_name) or found.get(setting_name) or QUERIES_FILE)
    for path in paths:
        if f"{FOLDER}/{path.name}" not in known | own:
            names = ", ".join(f"{name}.yaml" for name in FILES_BY_GROUP.values())
            problems.append(
                f"Unknown file {FOLDER}/{path.name}. The names are {names}, queries.yaml, routes.yaml and fields.yaml"
            )
    if problems:
        raise ConfigurationError("; ".join(problems))
    return found, advanced


def as_written(message: str) -> str:
    """Name settings as they appear in the files instead of as variables."""

    def name(found: re.Match[str]) -> str:
        setting = BY_NAME.get(found[1])
        if setting is None or setting.kind == "secret":
            return found[0]
        return f"{setting.key}{f': {found[2]}' if found[2] else ''} ({setting.file})"

    return re.sub(r"\b(RAG_[A-Z0-9_]+)(?:=(\w+))?", name, message)


def unknown_names(names: Any, data: dict[str, Any]) -> list[str]:
    """RAG_ names that nothing reads: almost always a typing mistake."""

    def referenced(value: Any) -> set[str]:
        if isinstance(value, dict):
            own = {v for k, v in value.items() if str(k).endswith("_env") and isinstance(v, str)}
            return own.union(*(referenced(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(referenced(item) for item in value))
        return set()

    known = BY_NAME.keys() | EARLIER.keys() | referenced(data)
    return sorted(name for name in names if name.startswith("RAG_") and name not in known)


# Building the configuration


def apply(
    data: dict[str, Any], environ: Any, read: Callable[[str], dict[str, Any]], *, starter: bool
) -> dict[str, Any]:
    """Put the settings on top of rag.yaml, or on top of the starter defaults when there is no rag.yaml."""
    problems: list[str] = []
    given: dict[str, Any] = {}
    for setting in SETTINGS:
        raw = str(environ.get(setting.name) or "").strip()
        if raw:
            try:
                given[setting.name] = parse(setting, raw)
            except ValueError as exc:
                problems.append(str(exc))
    for name, (setting_name, meaning) in EARLIER.items():
        raw = str(environ.get(name) or "").strip().lower()
        if raw in meaning:
            given.setdefault(setting_name, meaning[raw])
    if problems:
        raise ConfigurationError("; ".join(problems))
    if starter:
        # The files of config/ list every default. Written out, a default is still not a request.
        given = {name: value for name, value in given.items() if value != default_of(BY_NAME[name])}
    values = dict(given)
    if starter:
        for setting in SETTINGS:
            chosen = setting.path and get(data, setting.path) is not None  # under `advanced`
            if setting.name not in values and setting.default is not None and not chosen:
                values[setting.name] = default_of(setting)
    if "RAG_AI_ENABLED" not in values and get(data, "generation.enabled") is None and (starter or given):
        values["RAG_AI_ENABLED"] = "RAG_AI_MODEL" in given
    if not values:
        return data

    def on(name: str) -> bool:
        setting = BY_NAME[name]
        if name in values:
            return bool(values[name])
        if name == "RAG_SAVE_TEXT":  # on unless rag.yaml says otherwise
            return get(data, setting.path) is not False
        return bool(setting.path and get(data, setting.path))

    def in_yaml(setting: Setting, name: str) -> bool:
        section = get(data, setting.path.rpartition(".")[0]) if setting.path else None
        section = section if isinstance(section, dict) else {}
        if name.endswith("_MODEL"):
            return bool(section.get("model") or section.get("models"))
        elsewhere = {"RAG_API_KEY": "api.api_key_env", "RAG_FIELDS_FILE": "metadata.fields"}
        path = elsewhere.get(name, BY_NAME[name].path)
        return bool(path and get(data, path))

    # A default never keeps a part on whose foundation was switched off; an explicit request is a mistake.
    for setting in SETTINGS:
        if setting.kind == "switch" and values.get(setting.name):
            missing = [name for name in setting.needs if not on(name)]
            if missing and setting.name in given:
                problems.append(f"{setting.name} needs {' and '.join(missing)} to be on")
            elif missing:
                values[setting.name] = False
            if setting.name in given or starter:
                for name in setting.requires:
                    if values[setting.name] and name not in values and not in_yaml(setting, name):
                        problems.append(f"{setting.name} needs {name} to be filled in")

    for setting in SETTINGS:
        if setting.path and setting.name in values:
            put(data, setting.path, values[setting.name])
    _search(data, values, given, starter, problems)
    _judge(data, values, given, starter, problems)
    _models(data, values, given)
    if get(data, "access.enabled") and values.get("RAG_ACCESS_RECORD_PATTERN"):
        if not get(data, "access.record_field"):
            problems.append("RAG_ACCESS_RECORD_PATTERN needs RAG_ACCESS_RECORD_FIELD to be filled in")
    if "RAG_FIELDS_FILE" in given:
        data["metadata"] = read(given["RAG_FIELDS_FILE"])
    before = set(get(data, "live_data.tools") or {})
    everything = _business_data(data, values, given, read, starter, problems) | before
    _routes(data, given, read, starter, everything - set(get(data, "live_data.tools") or {}), problems)
    for name, path in (("RAG_BLOCK_PATTERN", "blocked"), ("RAG_REDACT_PATTERN", "redact")):
        if name in given:
            put(data, f"guardrails.{path}_patterns", [given[name]])
    if "RAG_API_KEY" in given and not get(data, "api.api_key_env"):
        put(data, "api.api_key_env", "RAG_API_KEY")
    if "RAG_API_SCOPE" in values:
        pairs = [part.partition("=") for part in values["RAG_API_SCOPE"]]
        if all(name.strip() and value.strip() for name, _, value in pairs):
            put(data, "api.trusted_scope", {name.strip(): value.strip() for name, _, value in pairs})
        else:
            problems.append("RAG_API_SCOPE must look like name=value, separated by commas")
    _files(data, values, given, starter, problems)
    _stages(data, problems)
    sources = ("retrieval.enabled", "live_data.enabled", "context_files.enabled")
    if starter and not problems and not any(get(data, path) for path in sources):
        problems.append(
            "There is nothing to answer from. Switch on RAG_CONTEXT_FILES_ENABLED for a few files, a business "
            "database such as RAG_MARIADB_ENABLED, or RAG_SEARCH_ENABLED to search in documents"
        )
    if problems:
        raise ConfigurationError("; ".join(problems))
    return data


def _stages(data: dict[str, Any], problems: list[str]) -> None:
    """Name the rules that would never run. The configuration refuses them too, but without the setting."""
    rules = data.get("guardrails") or {}
    if not rules.get("enabled"):
        return
    stages = set(rules.get("stages") or STAGES)
    places = [
        ("RAG_PERSONAL_DATA_CHECKS", rules.get("redact_types")),
        ("RAG_PATTERN_CHECKS", rules.get("blocked_patterns") or rules.get("redact_patterns")),
        ("RAG_INJECTION_CHECKS", get(rules, "injection_detection.enabled")),
        ("RAG_CONTENT_SAFETY_CHECKS", get(rules, "content_safety.enabled")),
        *((f"RAG_OWN_RULE_{n}_CHECKS", get(rules, f"custom.rule_{n}.enabled")) for n in (1, 2, 3)),
    ]
    for name, used in places:
        looks = get(data, BY_NAME[name].path)
        if used and looks and not stages & set(looks):
            problems.append(f"{name} names only stages that are not in RAG_GUARDRAIL_STAGES")
    if get(rules, "topic.enabled") and "question" not in stages:
        problems.append("RAG_TOPIC_CHECK_ENABLED needs question in RAG_GUARDRAIL_STAGES")


def _files(
    data: dict[str, Any], values: dict[str, Any], given: dict[str, Any], starter: bool, problems: list[str]
) -> None:
    ingestion = get(data, "ingestion.enabled")
    if not ingestion and not get(data, "context_files.enabled"):
        return
    routing = "ingestion.page_routing"
    if values.get("RAG_PDF_PAGE_CHECK_ENABLED") and (
        not get(data, f"{routing}.stages") or {"RAG_PDF_METHOD", "RAG_PDF_PAGE_CHECK_METHOD"} & given.keys()
    ):
        stages = [values.get("RAG_PDF_METHOD", "pypdf"), values.get("RAG_PDF_PAGE_CHECK_METHOD", "ocr")]
        put(data, f"{routing}.stages", list(dict.fromkeys(stages)))
        if not get(data, f"{routing}.on_low_quality"):
            put(data, f"{routing}.on_low_quality", "keep")  # an empty page must not refuse the whole file
    if ingestion:
        _splitting(data, given, problems)
    if starter:
        kinds = set(get(data, "ingestion.file_types") or ())
        used = {*(get(data, "ingestion.per_call_methods") or ())}
        if "pdf" in kinds:
            used |= {get(data, "ingestion.pdf_method")}
            used |= set(get(data, f"{routing}.stages") or ()) if get(data, f"{routing}.enabled") else set()
        if kinds & {"png", "jpg"}:
            used.add(get(data, "ingestion.image_method"))
        if "llm" in used and "RAG_VISION_MODEL" not in given:
            problems.append("The extraction method llm needs RAG_VISION_MODEL to be filled in")


def _splitting(data: dict[str, Any], given: dict[str, Any], problems: list[str]) -> None:
    method = get(data, "ingestion.chunking.strategy")
    if method == "semantic":
        if not get(data, "embeddings.enabled"):
            problems.append("RAG_SPLIT_METHOD=semantic needs RAG_EMBEDDING_ENABLED to be on")
        put(data, "ingestion.chunking.overlap", 0)
    if "RAG_SPLIT_SEPARATOR" in given:
        mark = given["RAG_SPLIT_SEPARATOR"].replace("\\n", "\n").replace("\\t", "\t")
        put(data, "ingestion.chunking.separator", mark)
    size, overlap = get(data, "ingestion.chunking.size"), get(data, "ingestion.chunking.overlap")
    if "RAG_SPLIT_OVERLAP" not in given and isinstance(size, int) and overlap and overlap >= size:
        put(data, "ingestion.chunking.overlap", size // 10)
    elif isinstance(size, int) and isinstance(overlap, int) and overlap >= size:
        problems.append("RAG_SPLIT_OVERLAP must be smaller than RAG_SPLIT_SIZE")
    for wanted, name in (("separator", "RAG_SPLIT_SEPARATOR"), ("token", "RAG_SPLIT_TOKENIZER")):
        if method == wanted and not get(data, BY_NAME[name].path):
            problems.append(f"RAG_SPLIT_METHOD={wanted} needs {name} to be filled in")


def _search(
    data: dict[str, Any], values: dict[str, Any], given: dict[str, Any], starter: bool, problems: list[str]
) -> None:
    if "RAG_TABLE_PREFIX" in values:
        put(data, "tracking.namespace", values["RAG_TABLE_PREFIX"])
        put(data, "storage.namespace", f"{values['RAG_TABLE_PREFIX']}_chunks")
    if "RAG_SEARCH_ENABLED" in values:
        put(data, "retrieval.enabled", values["RAG_SEARCH_ENABLED"])
        if not values["RAG_SEARCH_ENABLED"]:
            for path in ("ingestion.enabled", "embeddings.enabled"):
                put(data, path, False)
    if values.get("RAG_SEARCH_DATABASE") and get(data, "storage.enabled"):
        backend = values["RAG_SEARCH_DATABASE"]
        put(data, "storage.backend", "pgvector" if backend == "postgresql" else backend)
        put(data, "storage.api_key_env", None)
        if backend == "postgresql":
            put(data, "storage.connection_env", "RAG_POSTGRES_URL")
        elif backend != "sqlite":
            # RAG_MARIADB_URL is the business database, which is often read-only.
            prefix = "RAG_SEARCH_MARIADB" if backend == "mariadb" else f"RAG_{backend.upper()}"
            put(data, "storage.connection_env", f"{prefix}_URL")
            if f"{prefix}_URL" not in given:
                problems.append(f"RAG_SEARCH_DATABASE={backend} needs {prefix}_URL to be filled in")
            if f"{prefix}_KEY" in given:
                put(data, "storage.api_key_env", f"{prefix}_KEY")
    embeddings = bool(get(data, "embeddings.enabled"))
    if "RAG_EMBEDDING_ENABLED" in values and "RAG_SEARCH_METHOD" not in given:
        if starter or not embeddings:
            put(data, "retrieval.strategy", "hybrid" if embeddings else "keyword")
    if not embeddings and given.get("RAG_SEARCH_METHOD") in ("vector", "hybrid"):
        problems.append(
            f"RAG_SEARCH_METHOD={given['RAG_SEARCH_METHOD']} needs RAG_EMBEDDING_ENABLED to be on"
        )
    if "RAG_SEARCH_RESULTS" in given:
        candidates = max(get(data, "retrieval.candidate_count") or 20, 4 * given["RAG_SEARCH_RESULTS"])
        put(data, "retrieval.candidate_count", min(1000, candidates))


def _judge(
    data: dict[str, Any], values: dict[str, Any], given: dict[str, Any], starter: bool, problems: list[str]
) -> None:
    """Who judges the results of a search, and what that needs."""
    lowest = given.get("RAG_RELEVANCE_MIN_SCORE")
    if not get(data, "retrieval_scoring.enabled"):
        if lowest is not None:
            problems.append("RAG_RELEVANCE_MIN_SCORE needs RAG_RELEVANCE_SCORING_ENABLED to be on")
        return
    if "RAG_RELEVANCE_METHOD" in given or not get(data, "retrieval_scoring.method"):
        judge = values.get("RAG_RELEVANCE_METHOD") or "ai"
        put(data, "retrieval_scoring.method", JUDGES[judge])
        if judge == "keyword":
            put(data, "retrieval_scoring.source", "retrieval")
    method = get(data, "retrieval_scoring.method")
    needs = {
        "reranker": ("reranker", "reranking.enabled", "RAG_RERANKING_ENABLED"),
        "llm_relevance": ("ai", "generation.enabled", "RAG_AI_ENABLED"),
        "similarity": ("similarity", "embeddings.enabled", "RAG_EMBEDDING_ENABLED"),
    }
    if method in needs and (starter or "RAG_RELEVANCE_METHOD" in given):
        judge, path, name = needs[method]
        if not get(data, path):
            problems.append(f"RAG_RELEVANCE_METHOD={judge} needs {name} to be on")
    if given.get("RAG_RELEVANCE_METHOD") == "keyword" and get(data, "retrieval.strategy") != "keyword":
        problems.append("RAG_RELEVANCE_METHOD=keyword needs RAG_SEARCH_METHOD to be keyword")
    if lowest is not None and method in needs and not 0 <= lowest <= 1:
        problems.append("RAG_RELEVANCE_MIN_SCORE must be between 0 and 1")


def _models(data: dict[str, Any], values: dict[str, Any], given: dict[str, Any]) -> None:
    models = data.setdefault("models", {})
    for alias, prefix in MODELS.items():
        if f"{prefix}_MODEL" not in given:
            continue
        entry: dict[str, Any] = {"model": given[f"{prefix}_MODEL"]}
        if f"{prefix}_URL" in given:
            entry["api_base"] = given[f"{prefix}_URL"]
        if f"{prefix}_KEY" in given:
            entry["api_key_env"] = f"{prefix}_KEY"
        if alias == "ai":
            temperature = str(values.get("RAG_AI_TEMPERATURE", "0")).lower()
            try:
                entry["temperature"] = None if temperature == "none" else float(temperature)
            except ValueError:
                raise ConfigurationError("RAG_AI_TEMPERATURE must be a number or none") from None
            entry["max_tokens"] = values.get("RAG_AI_MAX_TOKENS", 1024)
        models[alias] = entry

    def use(path: str, *aliases: str, replace: bool = False) -> None:
        """Name a model for a part that is on, unless rag.yaml already chose one."""
        section = path.rpartition(".")[0]
        if get(data, f"{section}.enabled") and (replace or not get(data, path)):
            chosen = next(
                (alias for alias in (*aliases, get(data, "generation.model")) if alias in models), None
            )
            if chosen:
                put(data, path, chosen)

    use("generation.model", "ai", replace="ai" in models)
    use("planning.model", "planner", "ai", replace="planner" in models)
    use("question_routing.model", "router", "ai", replace="router" in models)
    for path in (
        "sessions.rewrite_model",
        "sessions.summarisation.model",
        "retrieval.recovery.model",
        "retrieved_text_summary.model",
        "tool_result_summary.model",
    ):
        use(path, "ai")
    if get(data, "retrieval_scoring.method") == "llm_relevance":
        use("retrieval_scoring.model", "ai")
    for path in (
        "confidence.evaluator_model",
        "evidence_check.model",
        "guardrails.injection_detection.model",
        "guardrails.content_safety.model",
        "guardrails.topic.model",
        *(f"guardrails.custom.{name}.model" for name in get(data, "guardrails.custom") or {}),
    ):
        use(path, "check", "ai", replace="check" in models)
    use("escalation.model", "strong", replace="strong" in models)
    if "backup" in models and get(data, "fallback.enabled"):
        main = get(data, "generation.model")
        lists = data["fallback"].setdefault("models", {})
        for alias in {main, *(name for name in ("check", "planner", "router") if name in models)} - {None}:
            lists[alias] = ["backup"]
    if get(data, "embeddings.enabled"):
        if values.get("RAG_EMBEDDING_PROVIDER") == "local":
            put(data, "embeddings.provider", "sentence_transformers")
            if "RAG_EMBEDDING_MODEL" in given:
                put(data, "embeddings.model", given["RAG_EMBEDDING_MODEL"])
            models.pop("embedding", None)
        else:
            use("embeddings.model", "embedding", replace="embedding" in models)
    if "vision" in models and (get(data, "ingestion.enabled") or get(data, "context_files.enabled")):
        put(data, "ingestion.vision_model", "vision")


def _first(read: Callable[[str], dict[str, Any]], *names: str) -> dict[str, Any]:
    for name in names[:-1]:
        try:
            return read(name)
        except ConfigurationError as exc:
            if not isinstance(exc.__cause__, FileNotFoundError):
                raise
            missing = exc
    try:
        return read(names[-1])
    except ConfigurationError as exc:
        raise missing if len(names) > 1 and isinstance(exc.__cause__, FileNotFoundError) else exc


def _business_data(
    data: dict[str, Any],
    values: dict[str, Any],
    given: dict[str, Any],
    read: Callable[[str], dict[str, Any]],
    starter: bool,
    problems: list[str],
) -> set[str]:
    """Returns the names of all queries in the file, also of those for a database that is off."""
    chosen = {name: values.get(f"{prefix}_ENABLED") for name, (prefix, _) in SOURCES.items()}
    if not any(value is not None for value in chosen.values()):
        return set()
    live = data.setdefault("live_data", {})
    sources = live.setdefault("sources", {})
    if any(chosen.values()) and (starter or "RAG_QUERIES_FILE" in given or not live.get("tools")):
        name = given.get("RAG_QUERIES_FILE", QUERIES_FILE)
        try:
            extra = _first(read, name, *([] if "RAG_QUERIES_FILE" in given else [OLD_QUERIES_FILE]))
        except ConfigurationError as exc:
            if not isinstance(exc.__cause__, FileNotFoundError):
                raise
            problems.append(
                f"Business data needs the file {name} with your queries or tables (RAG_QUERIES_FILE)"
            )
            return set()
        tables = extra.pop("tables", None)
        if tables:
            put(data, "live_data.written.tables", tables)
        jobs = extra.pop("jobs", None)
        if jobs:
            put(data, "db_ingestion.jobs", jobs)
        sources.update(extra.pop("sources", None) or {})
        live.update(extra)
    for name, enabled in chosen.items():
        prefix, dialect = SOURCES[name]
        if enabled:
            sources[name] = {"dialect": dialect, "connection_env": f"{prefix}_URL"}
        elif enabled is False:
            sources.pop(name, None)
    # A query for a database that is switched off is simply not offered.
    every = set(live.get("tools") or {})
    off = {name for name in SOURCES if name not in sources}
    tools = {key: tool for key, tool in (live.get("tools") or {}).items() if get(tool, "source") not in off}
    live["tools"] = tools
    mode = live.get("mode") or "approved"
    tables = {
        key: found for key, found in (get(live, "written.tables") or {}).items() if key not in off and found
    }
    if get(live, "written.tables"):
        put(live, "written.tables", tables)
    jobs = get(data, "db_ingestion.jobs") or {}
    if jobs:
        put(data, "db_ingestion.jobs", {key: job for key, job in jobs.items() if get(job, "tool") in tools})
    for name, enabled in chosen.items():
        query = mode != "ai" and any(get(tool, "source") == name for tool in tools.values())
        if enabled and not query and not (mode != "approved" and name in tables):
            needed = {
                "approved": f"a query with `source: {name}`",
                "ai": f"readable tables under `tables: {name}:`",
                "both": f"a query with `source: {name}` or tables under `tables: {name}:`",
            }[mode]
            problems.append(f"{SOURCES[name][0]}_ENABLED needs {needed} in the queries file")
    live["enabled"] = bool(sources) and bool(tools if mode == "approved" else tables)
    if mode != "approved" and any(chosen.values()):
        if not tables and mode == "both":
            problems.append(f"RAG_SQL_MODE={mode} needs readable tables under `tables:` in the queries file")
        if not get(data, "generation.enabled"):
            problems.append(f"RAG_SQL_MODE={mode} needs RAG_AI_ENABLED to be on")
        if given.get("RAG_AI_CHOOSES_QUERIES") is False and not (
            get(data, "planning.enabled") or get(data, "question_routing.enabled")
        ):
            problems.append(
                f"RAG_SQL_MODE={mode} needs RAG_AI_CHOOSES_QUERIES, RAG_PLANNING_ENABLED or "
                "RAG_QUESTION_ROUTING_ENABLED to be on"
            )
    for name in ("RAG_DATA_SUMMARY_ENABLED", "RAG_DATABASE_IMPORT_ENABLED"):
        if given.get(name) and not live["enabled"]:
            problems.append(f"{name} needs a business database to be on")
    if given.get("RAG_DATABASE_IMPORT_ENABLED") and live["enabled"] and not get(data, "db_ingestion.jobs"):
        problems.append(
            "RAG_DATABASE_IMPORT_ENABLED needs a job in the queries file, for a query on a database that is on"
        )
    if "RAG_AI_CHOOSES_QUERIES" not in given and starter:
        live["auto_route"] = bool(
            live["enabled"] and get(data, "generation.enabled") and not get(data, "planning.enabled")
        )
    elif not live["enabled"]:
        live["auto_route"] = False
    if live.get("auto_route") and get(data, "planning.enabled"):
        problems.append(
            "RAG_AI_CHOOSES_QUERIES must be off when RAG_PLANNING_ENABLED is on; planning does both"
        )
    if live.get("auto_route") and not live.get("router_model"):
        live["router_model"] = get(data, "generation.model")
    if mode != "approved" and live["enabled"]:
        writer = "sql" if "sql" in (data.get("models") or {}) else None
        if writer or not get(live, "written.model"):
            put(live, "written.model", writer or get(data, "generation.model"))
    return every


def _routes(
    data: dict[str, Any],
    given: dict[str, Any],
    read: Callable[[str], dict[str, Any]],
    starter: bool,
    off: set[str],
    problems: list[str],
) -> None:
    """Read the routes, without the sources and queries that are switched off."""
    routing = data.get("question_routing") or {}
    if not routing.get("enabled") or (routing.get("routes") and "RAG_ROUTES_FILE" not in given):
        return
    try:
        found = read(given.get("RAG_ROUTES_FILE", ROUTES_FILE))
    except ConfigurationError as exc:
        if "RAG_ROUTES_FILE" in given or not isinstance(exc.__cause__, FileNotFoundError):
            raise
        found = {"routes": copy.deepcopy(DEFAULT_ROUTES)}
    routing.update(found)
    routes = routing.get("routes")
    if not isinstance(routes, dict) or not all(isinstance(route, dict) for route in routes.values()):
        return  # the configuration says what is wrong
    sources = {"sql": "live_data", "documents": "retrieval", "files": "context_files"}
    unused = {name for name, section in sources.items() if not get(data, f"{section}.enabled")}
    kept = {}
    for name, route in routes.items():
        if route.get("plan") is True and not get(data, "planning.enabled"):
            continue
        if isinstance(route.get("use"), list) and unused & {str(source) for source in route["use"]}:
            route["use"] = [source for source in route["use"] if source not in unused]
            if not route["use"]:
                continue
            if "sql" not in route["use"]:
                route.pop("queries", None)
        if isinstance(route.get("queries"), list) and off & {str(query) for query in route["queries"]}:
            route["queries"] = [query for query in route["queries"] if query not in off]
            if not route["queries"]:
                continue
        kept[name] = route
    routing["routes"] = kept
    if not kept:
        problems.append(
            "RAG_QUESTION_ROUTING_ENABLED needs a route in RAG_ROUTES_FILE that uses a part that is on"
        )


# Showing the list


def shown(setting: Setting) -> str:
    if setting.default is None:
        return ""
    if isinstance(setting.default, bool):
        return str(setting.default).lower()
    return str(setting.default)


def quoted(value: str) -> str:
    """Write a value so that reading it back gives the same text, whatever the password contains."""
    if value and all(char.isalnum() or char in "-_./:@,=+*?&%" for char in value):
        return value
    if not value:
        return ""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _comment(setting: Setting) -> list[str]:
    label = setting.label
    model = BY_NAME.get(re.sub("_(KEY|URL)$", "_MODEL", setting.name))
    if model is not None and model is not setting:
        label += f": {'AI model' if model.name == 'RAG_AI_MODEL' else re.split('[.,;]', model.label)[0]}"
    options = f" ({', '.join(setting.choices)})" if setting.choices else ""
    end = "" if "://" in label else "."
    needs = f" Needs {', '.join(BY_NAME[name].key for name in setting.needs)}." if setting.needs else ""
    return [f"# {line}" for line in textwrap.wrap(f"{label}{options}{end}{needs}", 108)]


def render_env(values: dict[str, str] | None = None) -> str:
    """A .env with every secret. Everything else is in render_files()."""
    values = values or {}
    lines = [
        "# Secrets for Configurable RAG: addresses with passwords, and keys. Keep this file private.",
        f"# Everything else is in the folder {FOLDER}/.",
    ]
    group = ""
    for setting in SETTINGS:
        if setting.kind != "secret":
            continue
        if setting.group != group:
            group = setting.group
            lines += ["", f"# {group}"]
        lines += [*_comment(setting), f"{setting.name}={quoted(values.get(setting.name, ''))}"]
    return "\n".join(lines) + "\n"


def scalar(text: str) -> str:
    """A text as YAML that reads back the same."""
    words = {"true", "false", "yes", "no", "on", "off", "y", "n", "null", "none"}
    if re.fullmatch(r"[A-Za-z_][\w ./@=+-]*", text, re.ASCII) and text == text.strip():
        if text.lower() not in words:
            return text
    if "\n" in text and re.fullmatch(r"\S[^\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029\ufeff]*", text):
        return "|-\n" + "\n".join(
            f"  {line}".rstrip() if not line.strip() else f"  {line}" for line in text.split("\n")
        )
    return json.dumps(text)


def yaml_value(setting: Setting, text: str) -> str:
    text = text.strip()
    if not text:
        return ""
    if setting.kind == "list":
        return f"[{', '.join(scalar(part.strip()) for part in text.split(',') if part.strip())}]"
    if setting.kind in ("switch", "integer", "number"):
        return text.lower()
    return scalar(text)


def render_files(values: dict[str, str] | None = None) -> dict[str, str]:
    """Every file of config/ with every setting, its meaning and its value."""
    values, files = values or {}, {}
    for group in GROUPS:
        name = f"{FOLDER}/{FILES_BY_GROUP[group]}.yaml"
        lines = [f"# {group}. Passwords and keys belong in .env, not here."]
        for setting in SETTINGS:
            if setting.group == group and setting.kind != "secret":
                value = yaml_value(setting, values.get(setting.name, shown(setting)))
                lines += ["", *_comment(setting), f"{setting.key}: {value}".rstrip()]
        files[name] = "\n".join(lines) + "\n"
    return files
