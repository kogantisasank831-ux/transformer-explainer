"""Try every connection the configuration needs and say in plain words what is wrong."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable

from .adapters import create_store
from .adapters.common import env, optional
from .config import Config
from .models import Budget, LiteLLMGateway
from .streaming import waits_for
from .tracking import create_tracking

MODEL_KEYS = ("model", "evaluator_model", "rewrite_model", "router_model", "vision_model")
HINTS = {
    "AuthenticationError": "the key was refused",
    "PermissionDeniedError": "the key may not use this model",
    "NotFoundError": "the server does not know this model name or address",
    "APIConnectionError": "the address cannot be reached",
    "InternalServerError": "the address cannot be reached or the server failed",
    "ServiceUnavailableError": "the address cannot be reached or the server is busy",
    "Timeout": "no answer in time",
    "RateLimitError": "the provider's limit or credit is used up",
    "BadRequestError": "the model refused the request; check its name and RAG_AI_TEMPERATURE",
}


def extras(config: Config) -> list[str]:
    """The pip extras the configuration needs."""
    c = config
    files = set(c.ingestion.file_types) if c.reads_files else set()
    methods = c.ingestion.methods_on() if files else set()
    local = c.embeddings.enabled and c.embeddings.provider == "sentence_transformers"
    semantic = c.guardrails.semantic().values() if c.guardrails.enabled else ()
    reads = {source.dialect for source in c.live_data.sources.values()} if c.live_data.enabled else set()
    needed = {
        "llm": bool(models_in_use(c)),
        "elasticsearch": c.storage.enabled and c.storage.backend == "elasticsearch",
        "qdrant": c.storage.enabled and c.storage.backend == "qdrant",
        "postgres": c.storage.enabled and c.storage.backend == "pgvector" and c.embeddings.enabled,
        "local-models": local
        or c.reranking.enabled
        or any(guard.provider == "transformers" for guard in semantic),
        "mysql": "mysql" in reads or (c.storage.enabled and c.storage.backend == "mariadb"),
        "sql": c.live_data.enabled and c.live_data.mode != "approved",
        "api": c.api.enabled or c.chat_page.enabled,
        "structured": c.structured_output.enabled,
        "evaluation": c.evaluation.enabled and c.evaluation.engine == "ragas",
        "files": bool(files - {"txt", "md"}),
        "documents": "docling" in methods,
        "tokenizers": c.ingestion.enabled and c.ingestion.chunking.strategy == "token",
        "ocr": "ocr" in methods,
        "tesseract": "tesseract" in methods,
        "vision": "vlm" in methods,
    }
    return [name for name, on in needed.items() if on]


def secrets(config: Config) -> set[str]:
    """Values that must not be printed: every variable the configuration names, and passwords in addresses."""
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if str(key).endswith("_env") and isinstance(item, str) and key != "model_env":
                    text = os.environ.get(item, "")
                    found.add(text)
                    if "@" in text:
                        found.add(text.rpartition("@")[0].rpartition(":")[2])
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(config.model_dump())
    return {value for value in found if len(value) > 3}


def reason(exc: BaseException, hidden: set[str]) -> str:
    """The deepest cause is the useful one: "password authentication failed", not "operation failed"."""
    while exc.__cause__ is not None:
        exc = exc.__cause__
    exc = getattr(exc, "orig", None) or exc
    text = " ".join(str(exc).split()) or type(exc).__name__
    for value in sorted(hidden, key=len, reverse=True):
        text = text.replace(value, "***")
    return text[:300]


def models_in_use(config: Config) -> list[str]:
    used: list[str] = []

    def walk(value: Any) -> None:
        if not isinstance(value, dict) or value.get("enabled") is False:
            return
        for key, item in value.items():
            if key in MODEL_KEYS and item in config.models:
                used.append(item)
            walk(item)

    values = config.model_dump(exclude={"models", "fallback"})
    walk(values)
    if config.fallback.enabled:
        used += [alias for targets in config.fallback.models.values() for alias in targets]
    return list(dict.fromkeys(used))


def check(config: Config, base: Path, *, models: bool = True) -> list[dict[str, Any]]:
    hidden, results = secrets(config), []

    def attempt(name: str, action: Callable[[], str | None]) -> None:
        try:
            results.append({"part": name, "ok": True, "message": action() or "works"})
        except Exception as exc:
            results.append({"part": name, "ok": False, "message": reason(exc, hidden)})

    def tracking() -> None:
        store = create_tracking(config)
        try:
            store.prepare()
            if config.generation.enabled:
                store.saver()
        finally:
            store.close()

    attempt("PostgreSQL for chat history and audit trail", tracking)
    if config.storage.enabled:

        def search() -> str | None:
            store = create_store(config, base)
            try:
                return store.ping()  # type: ignore[attr-defined]
            finally:
                store.close()

        attempt(f"Document search ({config.storage.backend})", search)
    if config.context_files.enabled:
        from .context_files import state

        attempt("Context files", lambda: state(config, base))
    if config.live_data.enabled:
        from .live import LiveTools

        def query(source: str) -> Callable[[], str | None]:
            def run() -> None:
                live = LiveTools(config, base)
                try:
                    with live._engine(source).connect() as con:
                        con.exec_driver_sql("SELECT 1")
                finally:
                    live.close()

            return run

        for source in config.live_data.sources:
            attempt(f"Business data ({source})", query(source))
        if config.live_data.mode != "approved":
            for source in config.live_data.written.tables:
                attempt(
                    f"Tables the AI may read ({source})", lambda source=source: _tables(config, base, source)
                )
    needs = extras(config)
    if "tesseract" in needs:

        def tesseract() -> str:
            sdk, wanted = optional("pytesseract", "tesseract"), config.ingestion.tesseract_languages
            try:
                missing = set(wanted.split("+")) - set(sdk.get_languages())
            except sdk.TesseractNotFoundError:
                raise ValueError("install the program Tesseract on this computer") from None
            if missing:
                raise ValueError(f"install the Tesseract languages {', '.join(sorted(missing))}")
            return "works"

        attempt("Tesseract", tesseract)
    for name, needed, module, extra in (
        ("Reranking", config.reranking.enabled, "sentence_transformers", "local-models"),
        ("JSON answers", config.structured_output.enabled, "jsonschema", "structured"),
        ("PDF, Office and web files", "files" in needs, "pdfplumber", "files"),
        ("Docling", "documents" in needs, "docling", "documents"),
        ("OCR", "ocr" in needs, "rapidocr", "ocr"),
        ("Local vision model", "vision" in needs, "docling", "vision"),
    ):
        if needed:
            attempt(
                name,
                lambda module=module, extra=extra: optional(module, extra) and "installed, not tried",
            )
    if config.api.enabled:

        def api() -> str:
            for module in ("fastapi", "uvicorn"):
                optional(module, "api")
            if config.api.documents.enabled:
                optional("python_multipart", "api")
                folder = base / config.api.documents.folder
                if not folder.is_dir():
                    return f"ready to start; calls with a path need the folder {folder}"
            env(config.api.api_key_env)
            return "ready to start"

        attempt("API", api)
    if config.chat_page.enabled:

        def page() -> str:
            for module in ("fastapi", "uvicorn"):
                optional(module, "api")
            return "start it with: rag chat"

        attempt("Chat page", page)
    if config.streaming.enabled:
        waiting = waits_for(config)
        shown = f"shows the steps; the words wait for: {', '.join(waiting)}" if waiting else "word by word"
        attempt("Streaming", lambda: shown)
    if models:
        _check_models(config, attempt)
    return results


def _tables(config: Config, base: Path, source: str) -> str:
    """Whether every listed table and column exists."""
    from .live import LiveTools
    from .written_sql import Failed, secure

    dialect, tables = config.live_data.sources[source].dialect, config.live_data.written.tables[source]
    live = LiveTools(config, base)
    try:
        for name, table in tables.items():
            every = {**table.columns, **dict.fromkeys(table.scope, "")}
            plain = {name: table.model_copy(update={"columns": every, "scope": {}})}
            sql, _ = secure(f"SELECT * FROM {name}", plain, dialect, {}, 1)
            try:
                live.explain(source, sql, {}, Budget.from_config(config))
            except Failed as exc:
                raise ValueError(f"{name}: {exc}") from None
    finally:
        live.close()
    return f"{len(tables)} found"


def _check_models(config: Config, attempt: Callable[..., None]) -> None:
    # Each model is tried by itself: a working backup must not hide a broken first choice.
    alone = config.model_copy(
        update={
            "fallback": config.fallback.model_copy(update={"enabled": False}),
            "retry": config.retry.model_copy(update={"enabled": False}),
        }
    )
    gateway = LiteLLMGateway(alone)

    def call(alias: str) -> Callable[[], str]:
        def run() -> str:
            budget = Budget.from_config(alone)
            try:
                if config.embeddings.enabled and alias == config.embeddings.model:
                    length = len(gateway.embed(alias, ["test"], budget)[0])
                    if length != config.embeddings.dimensions:
                        raise ValueError(
                            f"the model returns {length} dimensions, not {config.embeddings.dimensions}; "
                            f"set RAG_EMBEDDING_DIMENSIONS={length}"
                        )
                else:
                    gateway.call(alias, [{"role": "user", "content": "Reply with the word OK."}], budget)
            except ValueError:
                raise
            except Exception:
                failed = next((e for e in reversed(budget.trace) if e.get("error_type")), None)
                if failed is None:
                    raise
                kind = failed["error_type"]
                raise ValueError(f"{HINTS.get(kind, 'the call failed')} ({kind})") from None
            return "works"

        return run

    try:
        for alias in models_in_use(config):
            attempt(f"AI model ({alias})", call(alias))
    finally:
        gateway.close()
