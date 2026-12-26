"""Strict configuration: absent or disabled optional sections never execute."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Annotated, Any, Literal, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .errors import ConfigurationError


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Feature(Strict):
    enabled: bool = False


class Deployment(Strict):
    name: str
    model: str | None = None
    model_env: str | None = None
    api_base: str | None = None
    api_base_env: str | None = None
    api_key_env: str | None = None
    weight: float = Field(1.0, gt=0)
    rpm: int | None = Field(None, ge=1)
    tpm: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def check(self) -> Deployment:
        if bool(self.model) == bool(self.model_env):
            raise ValueError("Deployment requires exactly one of model or model_env")
        return self


class Routing(Feature):
    strategy: Literal["simple-shuffle", "least-busy", "latency-based-routing", "usage-based-routing"] = (
        "simple-shuffle"
    )
    cooldown_seconds: float = Field(30, ge=0)
    allowed_failures: int = Field(1, ge=0)
    redis_url_env: str | None = None


class Model(Strict):
    model: str | None = None
    model_env: str | None = None
    api_base: str | None = None
    api_base_env: str | None = None
    api_key_env: str | None = None
    temperature: float | None = Field(0, ge=0, le=2)  # null: do not send (reasoning models)
    max_tokens: int = Field(1024, ge=1, le=32768)
    deployments: list[Deployment] = Field(default_factory=list)
    guardrails: list[str] = Field(default_factory=list)  # gateway mode only

    @model_validator(mode="after")
    def check(self) -> Model:
        if self.deployments:
            if self.model or self.model_env or self.api_base or self.api_base_env or self.api_key_env:
                raise ValueError("Use deployments or a single model endpoint, not both")
            if len({d.name for d in self.deployments}) != len(self.deployments):
                raise ValueError("Deployment names must be unique")
        elif bool(self.model) == bool(self.model_env):
            raise ValueError("Specify exactly one of model or model_env")
        return self


class Embeddings(Feature):
    provider: Literal["litellm", "sentence_transformers"] = "litellm"
    model: str | None = None
    dimensions: int = Field(384, ge=1, le=65536)
    batch_size: int = Field(32, ge=1, le=256)
    revision: str = "default"  # increment when model behind an endpoint changes


SplitMethod = Literal[
    "recursive",
    "fixed",
    "sentence",
    "paragraph",
    "heading",
    "page",
    "separator",
    "token",
    "semantic",
    "none",
]
PdfMethod = Literal["pypdf", "pdfplumber", "pdfium", "docling", "ocr", "tesseract", "vlm", "llm"]
ImageMethod = Literal["ocr", "tesseract", "vlm", "llm"]
OfficeMethod = Literal["simple", "docling"]
METHODS: dict[str, tuple[str, ...]] = {
    "pdf": get_args(PdfMethod),
    "image": get_args(ImageMethod),
    "office": get_args(OfficeMethod),
    "text": ("simple",),
}
# Small libraries, installed together, so that any call may use them. The others cost money, time or disk space.
LIGHT_METHODS = {"simple", "pypdf", "pdfplumber", "pdfium"}


class Chunking(Strict):
    strategy: SplitMethod = "recursive"
    size: int = Field(1200, ge=16, le=100000)
    overlap: int = Field(120, ge=0)
    separator: str | None = Field(None, min_length=1, max_length=200)
    tokenizer: str | None = None
    semantic_threshold: float = Field(0.65, ge=-1, le=1)

    @field_validator("strategy", mode="before")
    @classmethod
    def earlier_name(cls, value: Any) -> Any:
        return "heading" if value == "structure" else value

    @model_validator(mode="after")
    def check(self) -> Chunking:
        if self.overlap >= self.size:
            raise ValueError("chunk overlap must be less than size")
        if self.strategy == "semantic" and self.overlap != 0:
            raise ValueError("semantic chunking requires overlap: 0")
        if self.strategy == "token" and not self.tokenizer:
            raise ValueError("token chunking requires tokenizer")
        if self.strategy == "separator" and not self.separator:
            raise ValueError("splitting at a separator requires separator")
        return self


class Splitting(Strict):
    """What one call may choose. Anything left out comes from the settings."""

    method: SplitMethod | None = None
    size: int | None = None
    overlap: int | None = None
    separator: str | None = None


class Extraction(Strict):
    """What one call may choose. Anything left out comes from the settings."""

    method: PdfMethod | OfficeMethod | None = None
    prompt: str | None = Field(None, min_length=1, max_length=8000)


class PageRouting(Feature):
    stages: list[PdfMethod] = ["pypdf", "ocr"]
    min_chars: int = Field(40, ge=1)
    min_alphanumeric_ratio: float = Field(0.35, ge=0, le=1)
    max_replacement_ratio: float = Field(0.02, ge=0, le=1)
    on_low_quality: Literal["error", "keep"] = "error"

    @field_validator("stages", mode="before")
    @classmethod
    def earlier_names(cls, value: Any) -> Any:
        names = {"native": "pypdf", "remote": "llm"}
        if not isinstance(value, list):
            return value
        return [names.get(v, v) if isinstance(v, str) else v for v in value]

    @model_validator(mode="after")
    def check(self) -> PageRouting:
        if not self.stages or len(set(self.stages)) != len(self.stages):
            raise ValueError("PDF stages must be nonempty and unique")
        return self


class Ingestion(Feature):
    file_types: list[Literal["txt", "md", "pdf", "docx", "pptx", "html", "csv", "xlsx", "png", "jpg"]] = [
        "txt",
        "md",
    ]
    pdf_method: PdfMethod = "pypdf"
    pdf_fallback: Literal["ocr", "tesseract", "vlm", "llm"] | None = None  # for pages with too little text
    page_routing: PageRouting = Field(default_factory=PageRouting)
    image_method: ImageMethod = "ocr"
    office_method: OfficeMethod = "simple"  # docx, pptx, xlsx, html and csv
    # Methods that a single call may name besides the ones above and the small libraries.
    per_call_methods: list[Literal["docling", "ocr", "tesseract", "vlm", "llm"]] = Field(default_factory=list)
    vision_model: str | None = None
    extraction_prompt: str | None = Field(None, min_length=1, max_length=8000)
    extraction_prompt_file: str | None = None
    tesseract_languages: str = Field("eng", pattern=r"^[A-Za-z_]+(\+[A-Za-z_]+)*$")
    render_scale: float = Field(1.5, ge=0.5, le=3)
    max_image_pixels: int = Field(16000000, ge=10000)
    min_extracted_chars: int = Field(40, ge=1)
    # A page with fewer tokens is read again with the next method. Replaces the two limits in characters.
    min_page_tokens: int | None = Field(None, ge=1, le=10000)
    max_pages: int = Field(200, ge=1, le=10000)
    vlm_model: Literal["smoldocling", "granite_docling"] = "granite_docling"
    max_file_bytes: int = Field(20 * 1024 * 1024, ge=1, le=1024 * 1024 * 1024)
    download_hosts: list[str] = Field(default_factory=list)  # servers that files may be downloaded from
    chunking: Chunking = Field(default_factory=Chunking)

    @model_validator(mode="before")
    @classmethod
    def renamed(cls, data: Any) -> Any:
        for old, new in (
            ("pdf_mode", "pdf_method: pypdf, docling, ocr, vlm or llm (native is docling, remote is llm)"),
            ("extractor", "office_method: simple or docling"),
        ):
            if isinstance(data, dict) and old in data:
                raise ValueError(f"ingestion.{old} was replaced by {new}")
        return data

    def methods_on(self) -> set[str]:
        """Every method that a file can need."""
        kinds, on = set(self.file_types), {str(method) for method in self.per_call_methods}
        if "pdf" in kinds:
            on |= set(self.page_routing.stages) if self.page_routing.enabled else {self.pdf_method}
            on |= {self.pdf_fallback} if self.pdf_fallback else set()
        if kinds & {"png", "jpg"}:
            on.add(self.image_method)
        if kinds & {"docx", "pptx", "html", "csv", "xlsx"}:
            on.add(self.office_method)
        return on


class ContextFiles(Feature):
    """Files that go to the model whole, with every question. They need no storage and no ingestion."""

    folder: str = Field("context", min_length=1)
    max_chars: int = Field(60000, ge=256, le=1000000)  # all files together


class FieldRule(Strict):
    type: Literal["string", "integer", "number", "boolean", "date", "list"]  # list: several texts
    required: bool = False
    operators: list[Literal["eq", "in", "gt", "gte", "lt", "lte"]] = ["eq", "in"]


class Condition(Strict):
    field: str
    op: Literal["eq", "in", "gt", "gte", "lt", "lte"] = "eq"
    value: Any


class Group(Strict):
    op: Literal["and", "or"]
    conditions: list[Condition | Group] = Field(min_length=1, max_length=100)


Filter = Condition | Group


class Metadata(Strict):
    fields: dict[str, FieldRule] = Field(default_factory=dict)
    mandatory_filter: Filter | None = None
    # These values MUST be supplied by the trusted caller, never by the LLM.
    scope_fields: list[str] = Field(default_factory=list)


class Access(Feature):
    """Each document names the people who may see it. Checked before every search."""

    people_field: str = "allowed_people"  # document field with the names; "*" is everyone
    user: str = "user_id"  # trusted value, given by the application, that names the person who asks
    record_field: str | None = None  # document field with a record number, such as rfq_id
    record_pattern: str | None = Field(None, min_length=1, max_length=500)  # how a number looks in a question

    @model_validator(mode="after")
    def check(self) -> Access:
        if not self.enabled:
            return self
        if self.record_pattern:
            if not self.record_field:
                raise ValueError("access.record_pattern requires access.record_field")
            try:
                empty = re.compile(self.record_pattern).search("")
            except re.error:
                raise ValueError("access.record_pattern is not a valid regular expression") from None
            if empty:
                raise ValueError("access.record_pattern must not match an empty text")
        if self.record_field == self.people_field:
            raise ValueError("access.record_field and access.people_field must differ")
        return self


class Storage(Feature):
    backend: Literal["sqlite", "qdrant", "pgvector", "elasticsearch", "mariadb"] = "sqlite"
    connection_env: str | None = None
    api_key_env: str | None = None
    path: str = "data/rag.sqlite3"
    namespace: str = "rag_chunks"
    timeout_seconds: float = Field(10, gt=0, le=120)
    # pgvector and MariaDB. hnsw is approximate and fast on large collections; exact compares every vector.
    vector_index: Literal["hnsw", "exact"] = "hnsw"

    @model_validator(mode="after")
    def check(self) -> Storage:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", self.namespace):
            raise ValueError("namespace must be a lowercase SQL-safe identifier, at most 40 characters")
        if self.enabled and self.backend != "sqlite" and not self.connection_env:
            raise ValueError("external storage requires connection_env")
        return self


class Recovery(Feature):
    model: str | None = None
    max_attempts: Annotated[int, Field(ge=1, le=3)] = 1  # further searches, each in other words
    min_hits: Annotated[int, Field(ge=1, le=20)] = 1


class Retrieval(Feature):
    strategy: Literal["vector", "keyword", "hybrid"] = "keyword"
    candidate_count: int = Field(20, ge=1, le=1000)
    top_k: int = Field(5, ge=1, le=100)
    min_score: float | None = None
    min_rerank_score: float | None = None
    recovery: Recovery = Field(default_factory=Recovery)

    @model_validator(mode="after")
    def check(self) -> Retrieval:
        if self.top_k > self.candidate_count:
            raise ValueError("top_k cannot exceed candidate_count")
        if self.recovery.enabled and not self.enabled:
            raise ValueError("retrieval recovery requires retrieval")
        return self


class RetrievalScoring(Feature):
    # reranker, llm_relevance and similarity give 0 to 1; the scale of raw depends on the search and the question.
    method: Literal["raw", "linear", "sigmoid", "reranker", "similarity", "llm_relevance", "custom"] = "raw"
    source: Literal["retrieval", "reranker"] = "retrieval"
    minimum: float = 0.0
    maximum: float = 1.0
    slope: float = Field(1, gt=0)
    midpoint: float = 0.0
    model: str | None = None
    custom_name: str | None = None
    threshold: float | None = None


class ParentExpansion(Feature):
    mode: Literal["section", "document"] = "section"
    max_chunks: int = Field(20, ge=1, le=1000)
    max_chars: int = Field(12000, ge=100, le=1000000)


class StructuredOutput(Feature):
    schema_file: str | None = None
    provider_enforcement: bool = False


class BulkIngestion(Feature):
    max_records: int = Field(1000, ge=1, le=100000)
    max_manifest_bytes: int = Field(10485760, ge=1)
    continue_on_error: bool = False


class DBSyncJob(Strict):
    tool: str
    id_column: str
    text_columns: list[str] = Field(min_length=1)
    metadata_columns: dict[str, str] = Field(default_factory=dict)
    static_metadata: dict[str, Any] = Field(default_factory=dict)
    mode: Literal["snapshot", "incremental"] = "snapshot"
    delete_missing: bool = False
    watermark_column: str | None = None
    watermark_parameter: str | None = None
    initial_watermark: Any = None
    deleted_column: str | None = None


def retired(section: str, *keys: str) -> Any:
    """Name the replacement: a bare "extra input" error would not say where the setting went."""

    def check(cls: Any, data: Any) -> Any:
        for key in keys:
            if isinstance(data, dict) and key in data:
                raise ValueError(
                    f"{section}.{key} was removed: this data is now in PostgreSQL. Delete the setting; "
                    "use the tracking section for the connection and retention"
                )
        return data

    return model_validator(mode="before")(classmethod(check))


class Tracking(Strict):
    """Always on: PostgreSQL keeps chat history, usage, latency and the audit trail."""

    connection_env: str = "RAG_POSTGRES_URL"
    namespace: str = "rag"  # table prefix; give each application sharing a database its own
    retention_days: int = Field(365, ge=1, le=3650)
    store_text: bool = True  # questions, answers and tool parameters
    # How long a stopped request can be resumed. Until then its evidence is kept too. 0 switches it off.
    resume_hours: int = Field(1, ge=0, le=168)
    timeout_seconds: float = Field(10, ge=1, le=120)

    @model_validator(mode="after")
    def check(self) -> Tracking:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", self.namespace):
            raise ValueError(
                "tracking.namespace must be a lowercase SQL-safe identifier, at most 40 characters"
            )
        return self


class DBIngestion(Feature):
    _retired = retired("db_ingestion", "state_path")
    jobs: dict[str, DBSyncJob] = Field(default_factory=dict)


class EvaluationConfig(Feature):
    engine: Literal["builtin", "ragas"] = "builtin"
    metrics: list[Literal["context_precision", "context_recall", "answer_exact_match", "faithfulness"]] = [
        "context_precision",
        "context_recall",
    ]
    model: str | None = None
    max_cases: int = Field(100, ge=1, le=10000)
    minimum_scores: dict[str, float] = Field(default_factory=dict)
    max_unanswered_rate: float | None = Field(None, ge=0, le=1)


Place = Literal["question", "documents", "answer"]
PLACES: tuple[Place, ...] = get_args(Place)


class SemanticGuard(Feature):
    provider: Literal["llm", "transformers"] = "llm"
    model: str | None = None
    threshold: float = Field(0.5, ge=0, le=1)
    # What to look for, in your own words. The package adds the answer format around it.
    prompt: str | None = Field(None, min_length=1, max_length=8000)
    # Empty: the usual places for this guard, see Guardrails.semantic().
    applies_to: list[Place] | None = Field(None, min_length=1)
    blocked_labels: list[str] = ["unsafe"]
    policies: list[str] = Field(default_factory=list)
    max_segment_chars: int = Field(2000, ge=100, le=20000)
    tokenizer_max_tokens: int = Field(256, ge=16, le=2048)


class Reranking(Feature):
    model: str | None = None


class Generation(Feature):
    model: str | None = None
    require_citations: bool = True
    # An answer that stops at max_tokens. enforce: withhold it; warn: show it with a note; ignore: do nothing.
    cut_off_answers: Literal["enforce", "warn", "ignore"] = "warn"
    prompt_file: str | None = None
    context_max_chars: int = Field(24000, ge=256, le=1000000)


class Confidence(Feature):
    method: Literal["claim_support", "relevance", "llm_rubric", "citation_coverage", "custom"] = (
        "claim_support"
    )
    custom_name: str | None = None
    aggregation: Literal["all", "weighted"] = "all"
    support_weight: float = Field(0.5, ge=0, le=1)
    min_combined_score: float = Field(0.8, ge=0, le=1)
    evaluator_model: str | None = None
    min_support_score: float = Field(0.85, ge=0, le=1)
    min_completeness_score: float = Field(0.8, ge=0, le=1)
    min_relevance_score: float = Field(0.5, ge=0, le=1)  # only for the method relevance


class Escalation(Feature):
    model: str | None = None
    max_attempts: int = Field(1, ge=1, le=3)


class Fallback(Feature):
    models: dict[str, list[str]] = Field(default_factory=dict)


class Retry(Feature):
    attempts: int = Field(1, ge=1, le=3)  # additional attempts per alias
    backoff_seconds: float = Field(0.25, ge=0, le=5)


class Guardrails(Feature):
    # When guardrails run at all: on the question, on what was found or added, on the written answer.
    stages: list[Place] = Field(list(PLACES), min_length=1)
    injection_detection: SemanticGuard = Field(default_factory=SemanticGuard)
    content_safety: SemanticGuard = Field(default_factory=SemanticGuard)
    topic: SemanticGuard = Field(default_factory=SemanticGuard)  # prompt: what questions may be about
    custom: dict[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")], SemanticGuard] = Field(
        default_factory=dict
    )
    mode: Literal["local_rules", "litellm_proxy"] = "local_rules"
    blocked_patterns: list[str] = Field(default_factory=list)
    redact_patterns: list[str] = Field(default_factory=list)
    redact_types: list[Literal["email", "phone", "card", "iban"]] = Field(default_factory=list)
    patterns_apply_to: list[Place] = Field(list(PLACES), min_length=1)  # blocked_ and redact_patterns
    redact_types_apply_to: list[Place] = Field(list(PLACES), min_length=1)
    message: str | None = Field(None, max_length=1000)  # shown to the person whose question is refused

    @model_validator(mode="after")
    def check(self) -> Guardrails:
        if reserved := {"injection", "content", "topic"} & set(self.custom):
            raise ValueError(f"custom guards need another name than {', '.join(sorted(reserved))}")
        for name, guard in {"topic": self.topic, **self.custom}.items():
            if guard.enabled and guard.provider == "llm" and not guard.prompt:
                raise ValueError(f"guard {name} needs a prompt")
        # A rule that never runs would give a false sense of safety.
        used = {name: guard.applies_to or [] for name, guard in self.semantic().items()}
        if self.blocked_patterns or self.redact_patterns:
            used["patterns"] = self.at(self.patterns_apply_to)
        if self.redact_types:
            used["redact_types"] = self.at(self.redact_types_apply_to)
        for name, places in used.items():
            if self.enabled and not places:
                raise ValueError(f"guard {name} looks only at stages that are not in guardrails.stages")
        return self

    def at(self, places: list[Place]) -> list[Place]:
        return [place for place in places if place in self.stages]

    def semantic(self) -> dict[str, SemanticGuard]:
        """The guards that are on, each with the places where it looks."""
        usual: list[tuple[str, SemanticGuard, list[Place]]] = [
            ("injection", self.injection_detection, ["question", "documents"]),
            ("content", self.content_safety, ["question", "documents", "answer"]),
            ("topic", self.topic, ["question"]),
            *((name, guard, ["question", "answer"]) for name, guard in self.custom.items()),
        ]
        return {
            name: guard.model_copy(update={"applies_to": self.at(guard.applies_to or places)})
            for name, guard, places in usual
            if guard.enabled
        }


class ToolParameter(Strict):
    type: Literal["string", "integer", "number", "boolean", "date"]
    source: Literal["request", "scope"] = "request"


class DataSource(Strict):
    dialect: Literal["postgresql", "mysql", "sqlite"]
    connection_env: str


class Tool(Strict):
    source: str
    description: str
    query_file: str | None = None
    sql: str | None = None  # the query itself, instead of a file
    parameters: dict[str, ToolParameter] = Field(default_factory=dict)
    max_rows: int = Field(100, ge=1, le=10000)
    timeout_seconds: int = Field(5, ge=1, le=60)

    @model_validator(mode="after")
    def check(self) -> Tool:
        if bool(self.query_file) == bool(self.sql):
            raise ValueError("A query needs either sql or query_file")
        return self


class ReadableTable(Strict):
    """A table that AI-written SQL may read. Nothing outside these columns can be reached."""

    description: str | None = Field(None, max_length=2000)
    columns: dict[str, str | None] = Field(min_length=1)  # name: what it means
    # Column: trusted value. Every query then sees only the rows of the person who asks.
    scope: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def names(self) -> ReadableTable:
        for name in (*self.columns, *self.scope):
            if not re.fullmatch(r"[\w$ ]{1,128}", name):
                raise ValueError("column names may contain only letters, digits, spaces, _ and $")
        return self


class WrittenSQL(Strict):
    """SQL that the AI writes. Used when live_data.mode is ai or both."""

    model: str | None = None
    rules: str | None = Field(None, max_length=20000)
    tables: dict[str, dict[str, ReadableTable]] = Field(default_factory=dict)  # by source
    max_rows: int = Field(100, ge=1, le=10000)
    timeout_seconds: int = Field(10, ge=1, le=60)
    repairs: int = Field(1, ge=0, le=3)  # how often a query that does not work may be corrected

    @model_validator(mode="after")
    def names(self) -> WrittenSQL:
        for name in (name for tables in self.tables.values() for name in tables):
            if not re.fullmatch(r"[\w$]{1,128}(\.[\w$]{1,128})?", name):
                raise ValueError("write a readable table as table or schema.table")
        return self


WRITE_SQL = "write_sql"  # the name under which the AI asks for a query to be written


class LiveData(Feature):
    # approved: only the queries in tools; ai: only queries the AI writes; both: approved ones first.
    mode: Literal["approved", "ai", "both"] = "approved"
    written: WrittenSQL = Field(default_factory=WrittenSQL)
    sources: dict[str, DataSource] = Field(default_factory=dict)
    tools: dict[str, Tool] = Field(default_factory=dict)
    # Default is explicit tool invocation; automatic routing is separately opt-in.
    auto_route: bool = False
    router_model: str | None = None
    max_tools: int = Field(2, ge=1, le=5)


class Concurrency(Feature):
    max_requests: int = Field(4, ge=1, le=64)


class APIDocuments(Feature):
    """Let API callers add and delete documents."""

    folder: str = Field("documents", min_length=1)  # a path in a call must stay inside it


class API(Feature):
    documents: APIDocuments = Field(default_factory=APIDocuments)
    concurrency: Concurrency = Field(default_factory=Concurrency)
    api_key_env: str | None = None
    host: str = "127.0.0.1"
    port: int = Field(8000, ge=1, le=65535)
    # API credentials are deployment-level. Dynamic tenant identity is not accepted in request bodies.
    trusted_scope: dict[str, Any] = Field(default_factory=dict)


class Streaming(Feature):
    """Show the steps of a question, and the words of the answer where no check could still refuse them."""

    # Show the words before the check that the answer names its sources. A refused answer is then taken back.
    before_source_check: bool = False


class ChatPage(Feature):
    """A web page to try the package on this computer: rag chat. It is never offered to other computers."""

    port: int = Field(8001, ge=1, le=65535)


class Limits(Strict):
    max_total_model_calls: int = Field(8, ge=1, le=100)
    request_deadline_seconds: float = Field(60, gt=0, le=3600)
    ingestion_deadline_seconds: float = Field(900, gt=0, le=86400)  # per document
    model_timeout_seconds: float = Field(20, gt=0, le=300)
    max_question_chars: int = Field(16000, ge=1, le=1000000)


class StepByStep(Feature):
    """The planner reads what a step found before it plans the next one."""

    max_steps: int = Field(3, ge=2, le=6)  # rounds of lookups for one question, the first one included


class Planning(Feature):
    model: str | None = None
    max_requirements: int = Field(6, ge=1, le=8)
    max_queries: int = Field(3, ge=1, le=5)
    step_by_step: StepByStep = Field(default_factory=StepByStep)
    timezone: str = "UTC"

    @model_validator(mode="after")
    def valid_timezone(self) -> Planning:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        if self.timezone == "UTC":
            return self
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("planning.timezone must be a valid IANA timezone") from None
        return self


RouteName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]


class QuestionRoute(Strict):
    """One way to answer: which sources a question of this kind may use."""

    description: str = Field(min_length=1, max_length=2000)  # what the AI reads to choose
    examples: list[str] = Field(default_factory=list, max_length=20)
    # model: the AI's own knowledge, without any source. It cannot be combined.
    use: list[Literal["sql", "documents", "files", "model"]] = Field(min_length=1)
    queries: list[str] | None = Field(None, min_length=1)  # only these approved queries, or write_sql
    plan: bool = False  # let the planner prepare the steps
    note: str | None = Field(None, max_length=1000)  # shown under every answer of this route

    @model_validator(mode="after")
    def check(self) -> QuestionRoute:
        if "model" in self.use and (len(self.use) > 1 or self.plan):
            raise ValueError("a route that uses model has no sources and no plan")
        if self.queries and "sql" not in self.use:
            raise ValueError("a route with queries must use sql")
        return self


class QuestionRouting(Feature):
    """Send each question down one of your routes. A question that fits none can use every source."""

    model: str | None = None
    routes: dict[RouteName, QuestionRoute] = Field(default_factory=dict)


class EvidenceCheck(Feature):
    model: str | None = None


class FollowupRetrieval(Feature):
    max_rounds: int = Field(2, ge=1, le=2)
    max_queries_per_round: int = Field(2, ge=1, le=3)


class Compression(Feature):
    model: str | None = None
    trigger_chars: int = Field(4000, ge=1, le=1000000)
    max_input_chars: int = Field(60000, ge=256, le=1000000)
    max_output_chars: int = Field(3000, ge=64, le=100000)


class SessionSummarisation(Feature):
    model: str | None = None
    max_input_chars: int = Field(60000, ge=256, le=1000000)
    max_output_chars: int = Field(3000, ge=64, le=100000)


class Sessions(Feature):
    _retired = retired("sessions", "path")
    scope_fields: list[str] = Field(default_factory=list)
    rewrite_model: str | None = None
    ttl_seconds: int = Field(3600, ge=1, le=2592000)
    recent_turns: int = Field(4, ge=1, le=20)
    max_history_chars: int = Field(16000, ge=256, le=100000)
    summarisation: SessionSummarisation = Field(default_factory=SessionSummarisation)


class Monitoring(Feature):
    """Shows usage totals. Recording them does not depend on this switch."""

    _retired = retired("monitoring", "path", "retention_days")


class Feedback(Feature):
    _retired = retired("feedback", "path", "retention_days")


class Freshness(Feature):
    timestamp_field: str = "updated_at"
    max_age_days: int | None = Field(None, ge=1, le=36500)
    document_key_field: str | None = None
    authority_field: str | None = None
    authority_order: list[str] = Field(default_factory=list)
    missing: Literal["exclude", "error"] = "exclude"


class Config(Strict):
    config_version: Literal[1] = 1
    tracking: Tracking = Field(default_factory=Tracking)
    retrieved_text_summary: Compression = Field(default_factory=Compression)
    tool_result_summary: Compression = Field(default_factory=Compression)
    sessions: Sessions = Field(default_factory=Sessions)
    monitoring: Monitoring = Field(default_factory=Monitoring)
    feedback: Feedback = Field(default_factory=Feedback)
    freshness: Freshness = Field(default_factory=Freshness)
    planning: Planning = Field(default_factory=Planning)
    question_routing: QuestionRouting = Field(default_factory=QuestionRouting)
    evidence_check: EvidenceCheck = Field(default_factory=EvidenceCheck)
    followup_retrieval: FollowupRetrieval = Field(default_factory=FollowupRetrieval)
    models: dict[str, Model] = Field(default_factory=dict)
    routing: Routing = Field(default_factory=Routing)
    retrieval_scoring: RetrievalScoring = Field(default_factory=RetrievalScoring)
    parent_expansion: ParentExpansion = Field(default_factory=ParentExpansion)
    structured_output: StructuredOutput = Field(default_factory=StructuredOutput)
    bulk_ingestion: BulkIngestion = Field(default_factory=BulkIngestion)
    db_ingestion: DBIngestion = Field(default_factory=DBIngestion)
    evaluation: EvaluationConfig = Field(default_factory=EvaluationConfig)
    models_file: str | None = None
    metadata_file: str | None = None
    tools_file: str | None = None
    metadata: Metadata = Field(default_factory=Metadata)
    access: Access = Field(default_factory=Access)
    storage: Storage = Field(default_factory=Storage)
    embeddings: Embeddings = Field(default_factory=Embeddings)
    ingestion: Ingestion = Field(default_factory=Ingestion)
    context_files: ContextFiles = Field(default_factory=ContextFiles)
    retrieval: Retrieval = Field(default_factory=Retrieval)
    reranking: Reranking = Field(default_factory=Reranking)
    generation: Generation = Field(default_factory=Generation)
    confidence: Confidence = Field(default_factory=Confidence)
    escalation: Escalation = Field(default_factory=Escalation)
    fallback: Fallback = Field(default_factory=Fallback)
    retry: Retry = Field(default_factory=Retry)
    guardrails: Guardrails = Field(default_factory=Guardrails)
    live_data: LiveData = Field(default_factory=LiveData)
    api: API = Field(default_factory=API)
    chat_page: ChatPage = Field(default_factory=ChatPage)
    streaming: Streaming = Field(default_factory=Streaming)
    limits: Limits = Field(default_factory=Limits)

    @property
    def reads_files(self) -> bool:
        """Whether the settings for reading files are used: to ingest them, or to turn them into Markdown."""
        return self.ingestion.enabled or self.context_files.enabled

    @model_validator(mode="before")
    @classmethod
    def access_fields(cls, data: Any) -> Any:
        """Declare the document fields that access needs, so that switching it on is enough."""
        access = data.get("access") if isinstance(data, dict) else None
        if not isinstance(access, dict) or access.get("enabled") is not True:
            return data
        metadata = data.get("metadata") or {}
        if not isinstance(metadata, dict):
            return data
        added: dict[str, Any] = {
            access.get("people_field", "allowed_people"): {"type": "list", "required": True}
        }
        if access.get("record_field"):
            added[access["record_field"]] = {"type": "string"}
        return {**data, "metadata": {**metadata, "fields": {**added, **(metadata.get("fields") or {})}}}

    @model_validator(mode="after")
    def dependencies(self) -> Config:
        def require(condition: bool, message: str) -> None:
            if not condition:
                raise ValueError(message)

        def model(alias: str | None) -> None:
            require(alias is not None and alias in self.models, f"Undefined model alias: {alias}")

        if self.feedback.enabled:
            require(self.tracking.store_text, "feedback requires tracking.store_text")

        for feature in (self.retrieved_text_summary, self.tool_result_summary):
            if feature.enabled:
                require(self.generation.enabled, "summarisation requires generation")
                require(
                    feature.max_output_chars < feature.max_input_chars,
                    "summary output must be smaller than input bound",
                )
                model(feature.model)
        if self.retrieved_text_summary.enabled:
            require(self.retrieval.enabled, "retrieved_text_summary requires retrieval")
        if self.tool_result_summary.enabled:
            require(self.live_data.enabled, "tool_result_summary requires live_data")
        if self.sessions.enabled:
            require(self.generation.enabled, "sessions requires generation")
            require(
                bool(self.sessions.scope_fields), "sessions requires trusted scope_fields (tenant and user)"
            )
            model(self.sessions.rewrite_model)
        if self.sessions.summarisation.enabled:
            require(self.sessions.enabled, "session summarisation requires sessions")
            require(
                self.sessions.summarisation.max_output_chars < self.sessions.max_history_chars,
                "session summary must fit history budget",
            )
            model(self.sessions.summarisation.model)
        if self.api.concurrency.enabled:
            require(self.api.enabled, "concurrency requires API")
        if self.api.documents.enabled:
            require(self.api.enabled and self.ingestion.enabled, "API documents require API and ingestion")
        if self.freshness.enabled:
            require(self.retrieval.enabled, "freshness requires retrieval")
            for field in (
                self.freshness.timestamp_field,
                self.freshness.document_key_field,
                self.freshness.authority_field,
            ):
                require(
                    field is None or field in self.metadata.fields,
                    "freshness fields must be declared metadata",
                )
            require(
                bool(self.freshness.authority_field) == bool(self.freshness.authority_order),
                "authority_field and authority_order are required together",
            )
            require(
                len(self.freshness.authority_order) == len(set(self.freshness.authority_order)),
                "duplicate authorities",
            )

        if self.storage.enabled and self.storage.backend == "qdrant":
            for rule in self.metadata.fields.values():
                require(
                    not (rule.type == "string" and set(rule.operators) - {"eq", "in"}),
                    "Qdrant does not support string range filters",
                )
        if self.ingestion.enabled or self.retrieval.enabled:
            require(self.storage.enabled, "ingestion/retrieval requires storage.enabled")
        if self.retrieval.enabled and self.retrieval.strategy != "keyword":
            require(self.embeddings.enabled, "vector/hybrid retrieval requires embeddings")
        if self.embeddings.enabled:
            require(self.storage.enabled, "embeddings requires storage")
            if self.embeddings.provider == "litellm":
                model(self.embeddings.model)
            else:
                require(bool(self.embeddings.model), "local embeddings requires model")
        if self.ingestion.enabled and self.ingestion.chunking.strategy == "semantic":
            require(self.embeddings.enabled, "semantic chunking requires embeddings")
        if self.retrieval.min_rerank_score is not None:
            require(self.reranking.enabled, "min_rerank_score requires reranking")
        if self.reranking.enabled:
            require(
                self.retrieval.enabled and bool(self.reranking.model),
                "reranking requires retrieval and model",
            )
        if self.generation.enabled:
            model(self.generation.model)
            require(
                self.retrieval.enabled or self.live_data.enabled or self.context_files.enabled,
                "generation requires an evidence source",
            )
        if self.context_files.enabled:
            require(self.generation.enabled, "context_files requires generation")
        for name, feature in (("chat_page", self.chat_page), ("streaming", self.streaming)):
            require(self.generation.enabled or not feature.enabled, f"{name} requires generation")
        if self.streaming.before_source_check:
            require(self.streaming.enabled, "streaming.before_source_check requires streaming")
        if self.planning.enabled:
            require(self.generation.enabled, "planning requires generation")
            require(not self.live_data.auto_route, "planning replaces live_data.auto_route; enable only one")
            model(self.planning.model)
        if self.planning.step_by_step.enabled:
            require(self.planning.enabled, "planning.step_by_step requires planning")
        if self.question_routing.enabled:
            require(self.generation.enabled, "question_routing requires generation")
            require(bool(self.question_routing.routes), "question_routing requires routes")
            model(self.question_routing.model)
            live = self.live_data
            offered = {
                *(live.tools if live.mode != "ai" else ()),
                *([WRITE_SQL] if live.mode != "approved" else ()),
            }
            sources = {
                "sql": live.enabled,
                "documents": self.retrieval.enabled,
                "files": self.context_files.enabled,
                "model": True,
            }
            for name, route in self.question_routing.routes.items():
                for source in route.use:
                    require(sources[source], f"route {name} uses {source}, which is switched off")
                require(
                    self.planning.enabled or not route.plan, f"route {name} has plan, which needs planning"
                )
                if unknown := set(route.queries or ()) - offered:
                    raise ValueError(f"route {name} names unknown queries: {', '.join(sorted(unknown))}")
        if self.evidence_check.enabled:
            require(self.generation.enabled, "evidence_check requires generation")
            model(self.evidence_check.model)
        if self.followup_retrieval.enabled:
            require(
                self.evidence_check.enabled and self.retrieval.enabled,
                "followup_retrieval requires evidence_check and retrieval",
            )
        if self.confidence.enabled:
            require(self.generation.enabled, "confidence requires generation")
            if self.confidence.method in ("claim_support", "relevance", "llm_rubric"):
                model(self.confidence.evaluator_model)
            if self.confidence.method == "custom":
                require(bool(self.confidence.custom_name), "custom confidence requires custom_name")
        if self.escalation.enabled:
            require(self.confidence.enabled, "escalation requires confidence")
            model(self.escalation.model)
        if self.retrieval.recovery.enabled:
            model(self.retrieval.recovery.model)
        if self.fallback.enabled:
            for source, targets in self.fallback.models.items():
                model(source)
                for target in targets:
                    model(target)
                require(
                    source not in targets and len(targets) == len(set(targets)),
                    "fallback list has a cycle/duplicate",
                )
            # Lists are one-level: they are not recursively expanded.
        if self.live_data.enabled:
            live = self.live_data
            require(live.mode != "approved" or bool(live.tools), "live_data requires tools")
            require(WRITE_SQL not in live.tools, f"{WRITE_SQL} is reserved; give the query another name")
            if live.mode != "approved":
                require(any(live.written.tables.values()), "AI-written SQL requires live_data.written.tables")
                require(set(live.written.tables) <= set(live.sources), "tables reference an undefined source")
                routed = self.question_routing.enabled and any(
                    "sql" in route.use for route in self.question_routing.routes.values()
                )
                require(
                    live.auto_route or self.planning.enabled or routed,
                    "AI-written SQL requires auto_route or planning, or a question route that uses sql",
                )
                model(live.written.model)
            for tool in self.live_data.tools.values():
                require(tool.source in self.live_data.sources, "tool references undefined source")
            if self.live_data.auto_route:
                require(self.generation.enabled, "auto_route requires generation")
                model(self.live_data.router_model)
        if self.api.enabled:
            require(bool(self.api.api_key_env), "API requires api_key_env")
        for name in self.metadata.fields:
            require(bool(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,63}", name)), "invalid metadata field name")
        require(
            set(self.metadata.scope_fields) <= self.metadata.fields.keys(),
            "scope_fields must be declared metadata",
        )
        fields = self.metadata.fields
        for name, rule in fields.items():
            require(
                rule.type != "list" or set(rule.operators) <= {"eq", "in"},
                f"metadata field {name} is a list and supports only eq and in",
            )
        require(
            all(fields[name].type != "list" for name in self.metadata.scope_fields),
            "scope_fields need a single value, not a list",
        )
        if self.access.enabled:
            access = self.access
            require(self.storage.enabled, "access requires document search (storage)")
            require(fields[access.people_field].type == "list", "access.people_field must have type list")
            if access.record_field:
                require(fields[access.record_field].type == "string", "access.record_field must be a string")
        if any(m.deployments for m in self.models.values()):
            require(self.routing.enabled, "Multiple deployments require routing.enabled")
        if self.embeddings.enabled and self.embeddings.provider == "litellm":
            require(
                not self.models[self.embeddings.model].deployments,
                "Embedding aliases must use one explicit embedding space",
            )
        if self.retrieval_scoring.enabled:
            require(self.retrieval.enabled, "retrieval_scoring requires retrieval")
            if "reranker" in (self.retrieval_scoring.source, self.retrieval_scoring.method):
                require(self.reranking.enabled, "reranker scoring requires reranking")
            if self.retrieval_scoring.method == "similarity":
                require(self.embeddings.enabled, "similarity scoring requires embeddings")
            if self.retrieval_scoring.method == "linear":
                require(
                    self.retrieval_scoring.maximum > self.retrieval_scoring.minimum,
                    "linear scoring maximum must exceed minimum",
                )
            if self.retrieval_scoring.method == "llm_relevance":
                model(self.retrieval_scoring.model)
            if self.retrieval_scoring.method == "custom":
                require(bool(self.retrieval_scoring.custom_name), "custom scoring requires custom_name")
        if self.parent_expansion.enabled:
            require(self.retrieval.enabled, "parent expansion requires retrieval")
        if self.structured_output.enabled:
            require(
                self.generation.enabled and bool(self.structured_output.schema_file),
                "structured output requires generation and schema_file",
            )
        if self.bulk_ingestion.enabled:
            require(self.ingestion.enabled, "bulk ingestion requires ingestion")
        if self.db_ingestion.enabled:
            require(
                self.ingestion.enabled and self.live_data.enabled,
                "DB ingestion requires ingestion and live data",
            )
            require(bool(self.db_ingestion.jobs), "DB ingestion requires jobs")
            for job in self.db_ingestion.jobs.values():
                require(job.tool in self.live_data.tools, "sync job tool is undefined")
                require(
                    set(job.metadata_columns) <= self.metadata.fields.keys(), "unknown mapped metadata field"
                )
                if job.mode == "incremental":
                    require(
                        bool(job.watermark_column and job.watermark_parameter)
                        and job.initial_watermark is not None,
                        "incremental sync requires watermark settings",
                    )
                    tool = self.live_data.tools[job.tool]
                    require(
                        job.watermark_parameter in tool.parameters
                        and tool.parameters[job.watermark_parameter].source == "request",
                        "watermark parameter must be a declared request parameter",
                    )
                    require(not job.delete_missing, "incremental sync cannot delete_missing; use tombstones")
        if self.evaluation.enabled:
            require(self.retrieval.enabled, "evaluation requires retrieval")
            require(bool(self.evaluation.metrics), "evaluation requires metrics")
            require(
                set(self.evaluation.minimum_scores) <= set(self.evaluation.metrics),
                "minimum_scores must reference selected metrics",
            )
            require(
                all(0 <= score <= 1 for score in self.evaluation.minimum_scores.values()),
                "minimum scores must be in [0,1]",
            )
            if self.evaluation.max_unanswered_rate is not None:
                require(
                    bool({"answer_exact_match", "faithfulness"} & set(self.evaluation.metrics)),
                    "max_unanswered_rate requires answer evaluation",
                )
            if "answer_exact_match" in self.evaluation.metrics or "faithfulness" in self.evaluation.metrics:
                require(self.generation.enabled, "answer evaluation requires generation")
            if "faithfulness" in self.evaluation.metrics and self.evaluation.engine == "builtin":
                require(
                    self.confidence.enabled and self.confidence.method == "claim_support",
                    "builtin faithfulness requires claim_support confidence",
                )
            if self.evaluation.engine == "ragas":
                model(self.evaluation.model)
        if self.reads_files:
            if "llm" in self.ingestion.methods_on():
                model(self.ingestion.vision_model)
            require(
                not (self.ingestion.page_routing.enabled and self.ingestion.pdf_fallback),
                "use either page_routing or pdf_fallback",
            )
        for semantic in self.guardrails.semantic().values():
            require(self.guardrails.enabled, "semantic guards require guardrails.enabled")
            require(bool(semantic.model), "semantic guard requires model")
            if semantic.provider == "llm":
                model(semantic.model)
        if self.guardrails.enabled:
            for pattern in self.guardrails.blocked_patterns + self.guardrails.redact_patterns:
                re.compile(pattern)
            if self.guardrails.mode == "litellm_proxy":
                require(
                    not self.guardrails.blocked_patterns
                    and not self.guardrails.redact_patterns
                    and not self.guardrails.redact_types,
                    "proxy mode uses gateway policies; local patterns require local_rules",
                )
                active = []
                for feature in (
                    self.retrieved_text_summary,
                    self.tool_result_summary,
                    self.sessions.summarisation,
                ):
                    if feature.enabled:
                        active.append(feature.model)
                if self.sessions.enabled:
                    active.append(self.sessions.rewrite_model)
                if self.planning.enabled:
                    active.append(self.planning.model)
                if self.question_routing.enabled:
                    active.append(self.question_routing.model)
                if self.evidence_check.enabled:
                    active.append(self.evidence_check.model)
                if self.generation.enabled:
                    active.append(self.generation.model)
                if self.confidence.enabled and self.confidence.evaluator_model:
                    active.append(self.confidence.evaluator_model)
                if self.escalation.enabled:
                    active.append(self.escalation.model)
                if self.retrieval.recovery.enabled:
                    active.append(self.retrieval.recovery.model)
                if self.live_data.enabled and self.live_data.auto_route:
                    active.append(self.live_data.router_model)
                if self.live_data.enabled and self.live_data.mode != "approved":
                    active.append(self.live_data.written.model)
                if self.retrieval_scoring.enabled and self.retrieval_scoring.method == "llm_relevance":
                    active.append(self.retrieval_scoring.model)
                if self.reads_files and self.ingestion.vision_model:
                    active.append(self.ingestion.vision_model)
                if self.evaluation.enabled and self.evaluation.engine == "ragas":
                    active.append(self.evaluation.model)
                for semantic in self.guardrails.semantic().values():
                    if semantic.provider == "llm":
                        active.append(semantic.model)
                if self.fallback.enabled:
                    active.extend(x for values in self.fallback.models.values() for x in values)
                for alias in filter(None, active):
                    require(bool(self.models[alias].guardrails), "proxy mode requires model guardrails")
        return self


class UniqueLoader(yaml.SafeLoader):
    """Reject duplicate YAML keys rather than silently overriding a policy."""


def _mapping(loader: UniqueLoader, node: yaml.MappingNode, deep: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str) or key in result:
            raise ConfigurationError("YAML keys must be unique strings")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def read_yaml(path: Path, *, empty: bool = False) -> dict[str, Any]:
    try:
        if path.stat().st_size > 1024 * 1024:
            raise ConfigurationError("Configuration file exceeds 1 MiB")
        value = yaml.load(path.read_text(encoding="utf-8-sig"), Loader=UniqueLoader)
        if value is None and empty:  # only comments
            return {}
        if not isinstance(value, dict):
            raise ConfigurationError("Configuration must be a mapping")
        return value
    except (OSError, UnicodeError, yaml.YAMLError, RecursionError) as exc:
        # The place, but never the text around it: it could be a password.
        mark = getattr(exc, "problem_mark", None)
        where = f", line {mark.line + 1}: this is not valid YAML" if mark else ""
        raise ConfigurationError(f"Cannot read configuration: {path.name}{where}") from exc


def locate(path: str | Path | None = None) -> tuple[Path, Path | None]:
    """The package folder and its rag.yaml, if any. Paths in the settings are relative to the folder."""
    chosen = Path(path or ".").resolve()
    if chosen.is_dir():
        yaml_file = chosen / "rag.yaml"
        return chosen, yaml_file if yaml_file.is_file() else None
    return chosen.parent, chosen


def load_config(path: str | Path | None = None) -> Config:
    """Read a folder: secrets from .env, everything else from config/, rag.yaml or both.

    Variables that are set win over .env, .env wins over config/, and config/ wins over rag.yaml.
    """
    from .settings import BY_NAME, apply, as_written, load_config_files, load_env_file, merge, unknown_names

    base, yaml_file = locate(path)
    if yaml_file is not None and not yaml_file.is_file():
        raise ConfigurationError(f"Cannot read configuration: {yaml_file.name}")
    env_file = load_env_file(base)
    data = _read_config(yaml_file) if yaml_file else {}
    unknown = unknown_names(env_file, data)
    if unknown:
        raise ConfigurationError(f"Unknown settings in .env: {', '.join(unknown)}")
    files, advanced = load_config_files(base)
    if yaml_file is None and not (env_file or files or any(os.environ.get(name) for name in BY_NAME)):
        raise ConfigurationError(f"No .env, config folder or rag.yaml found in {base}")
    settings = {**files, **{name: value for name, value in os.environ.items() if value.strip()}}
    merge(data, advanced)
    try:
        data = apply(data, settings, lambda name: read_yaml(base / name), starter=yaml_file is None)
    except ConfigurationError as exc:
        raise ConfigurationError(as_written(str(exc)) if files else str(exc)) from exc.__cause__
    try:
        return Config.model_validate(data)
    except (ValueError, RecursionError) as exc:
        # Pydantic messages can include input values. Keep public exception secret-free.
        details = (
            "; ".join(str(e["msg"]) for e in exc.errors()) if hasattr(exc, "errors") else "Invalid settings"
        )
        raise ConfigurationError(details) from None


def _read_config(path: Path) -> dict[str, Any]:
    data = read_yaml(path)
    for key, target in [
        ("models_file", "models"),
        ("metadata_file", "metadata"),
        ("tools_file", "live_data"),
    ]:
        if data.get(key) is not None:
            if not isinstance(data[key], str):
                raise ConfigurationError(f"{key} must be a path string")
            # Do not read tools for a disabled live-data section.
            if key == "tools_file" and not data.get("live_data", {}).get("enabled", False):
                continue
            extra = read_yaml(path.parent / data[key])
            if key == "tools_file" and extra.get("jobs"):
                data.setdefault("db_ingestion", {}).setdefault("jobs", extra.pop("jobs"))
            if target in data and target != "live_data":
                raise ConfigurationError(f"Use either {key} or inline {target}")
            if target == "live_data":
                conflicts = set(extra) & (set(data.get(target, {})) - {"enabled"})
                if conflicts:
                    raise ConfigurationError("Duplicate live_data settings across files")
                extra = {**extra, **data.get(target, {})}
            data[target] = extra
    return data
