"""Optional authenticated API. Only explicitly enabled operations are mounted."""

from __future__ import annotations

import hmac
import json
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import __version__
from .adapters.common import env, optional
from .config import Condition, Group, Strict, load_config, locate
from .errors import (
    AccessDenied,
    Busy,
    ConfigurationError,
    DocumentError,
    FeatureDisabled,
    GuardrailBlocked,
    RagError,
)
from .ingestion import BytesRequest, BytesSource, IngestOptions, IngestRequest, validated
from .pipeline import Rag, ToolCall
from .tracking import FeedbackInput, create_tracking

# Who is asking, when documents have lists of people. Whoever holds the API key is trusted to tell the truth here,
# so only a server that has checked the person's login may hold it, never a browser or an app on a phone.
PERSON_HEADER = "X-RAG-User"


class QueryRequest(Strict):
    question: str
    filters: Condition | Group | None = None
    tools: list[ToolCall] | None = None
    session_id: str | None = None
    request_id: str | None = None


class ToolRequest(Strict):
    parameters: dict[str, Any]


class BodyLimit:
    """Refuse a large or unauthorized body before it is read into memory."""

    def __init__(self, app: Any, limit: int, key: str) -> None:
        self.app, self.limit, self.key = app, limit, key.encode()

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        kind, _, sent = headers.get(b"authorization", b"").partition(b" ")
        if kind.lower() != b"bearer" or not hmac.compare_digest(sent.strip(), self.key):
            return await self._refuse(send, 401, "AccessDenied", "Invalid API credentials")
        length = headers.get(b"content-length", b"")
        if length.isdigit() and int(length) > self.limit:
            return await self._refuse(send, 413, "DocumentError", "The request is too large")
        read, answered = 0, False

        async def limited() -> Any:
            nonlocal read
            message = await receive()
            read += len(message.get("body", b""))
            if read > self.limit:
                raise TooLarge
            return message

        async def watched(message: Any) -> None:
            nonlocal answered
            answered = True
            await send(message)

        try:
            await self.app(scope, limited, watched)
        except TooLarge:
            if not answered:
                await self._refuse(send, 413, "DocumentError", "The request is too large")

    async def _refuse(self, send: Any, status: int, error: str, message: str) -> None:
        body = json.dumps({"error": error, "message": message}).encode()
        headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})


class TooLarge(BaseException):
    """Not an Exception, so that nothing between the reader and BodyLimit turns it into another error."""


def create_app(config_path: str | Path | None = None) -> Any:
    optional("fastapi", "api")
    from fastapi import Depends, FastAPI, File, Form, HTTPException, Request
    from fastapi.exceptions import RequestValidationError
    from fastapi.responses import JSONResponse
    from fastapi.security import HTTPBearer
    from starlette.concurrency import run_in_threadpool

    cfg, base = load_config(config_path), locate(config_path)[0]
    if not cfg.api.enabled:
        raise FeatureDisabled("API is disabled")
    expected_key = env(cfg.api.api_key_env)
    security = HTTPBearer(auto_error=True)
    scope = cfg.api.trusted_scope
    from .filters import combine, may_see

    if cfg.retrieval.enabled:
        combine(cfg.metadata, scope)

    if cfg.context_files.enabled:
        from .context_files import read

        read(cfg, base)  # say at the start what is missing, not at the first question

    def authenticate(credentials: Any = Depends(security)) -> None:
        if not hmac.compare_digest(credentials.credentials.encode(), expected_key.encode()):
            raise HTTPException(401, "Invalid API credentials")

    def asker(request: Any) -> dict[str, Any]:
        """The trusted scope of one request, with the person that the calling application names."""
        if not cfg.access.enabled:
            return scope
        names = request.headers.getlist(PERSON_HEADER)
        if len(names) != 1:
            raise AccessDenied(f"The header {PERSON_HEADER} must name the person who asks, once")
        try:
            person = names[0].encode("latin-1").decode("utf-8")  # servers read headers as Latin-1
        except UnicodeError:
            raise AccessDenied(f"The header {PERSON_HEADER} must be UTF-8 text") from None
        asking = {**scope, cfg.access.user: person}
        may_see(cfg.access, asking)
        return asking

    asker.__annotations__["request"] = Request  # a name inside this function is not found by FastAPI

    # One connection pool for every request. Creating it checks the address without connecting.
    tracking = create_tracking(cfg)
    runtime = None

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        nonlocal runtime
        # Do not accept requests that cannot be recorded.
        await run_in_threadpool(tracking.prepare)
        if cfg.generation.enabled:
            await run_in_threadpool(tracking.saver)
        if cfg.api.concurrency.enabled:
            from .runtime import Runtime

            runtime = Runtime(cfg, base, tracking)
        try:
            yield
        finally:
            if runtime is not None:
                await run_in_threadpool(runtime.close)
                runtime = None
            await run_in_threadpool(tracking.close)

    async def execute(operation: Any) -> Any:
        if cfg.api.concurrency.enabled:
            if runtime is None:
                raise Busy("API runtime is not started")
            return await runtime.run(operation)

        def once() -> Any:
            with Rag(cfg, base, tracking=tracking) as rag:
                return operation(rag)

        return await run_in_threadpool(once)

    app = FastAPI(
        title="Configurable RAG",
        version=__version__,
        lifespan=lifespan,
        dependencies=[Depends(authenticate)],
        docs_url=None,
        redoc_url=None,
    )

    # A file grows by a third as base64. The rest is room for the other fields.
    app.add_middleware(BodyLimit, limit=cfg.ingestion.max_file_bytes * 3 // 2 + 1_000_000, key=expected_key)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Any, exc: RequestValidationError) -> JSONResponse:
        # Without the value that was sent, which can be a whole file.
        details = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    @app.exception_handler(RagError)
    async def error_handler(request: Any, exc: RagError) -> JSONResponse:
        if isinstance(exc, Busy):
            return JSONResponse(
                status_code=429, content={"error": "Busy", "message": str(exc)}, headers={"Retry-After": "1"}
            )
        status = (
            403
            if isinstance(exc, (AccessDenied, GuardrailBlocked))
            else (422 if isinstance(exc, (ConfigurationError, DocumentError, FeatureDisabled)) else 503)
        )
        return JSONResponse(status_code=status, content={"error": type(exc).__name__, "message": str(exc)})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    if cfg.retrieval.enabled:

        @app.post("/retrieve")
        async def retrieve(request: QueryRequest, scope: Any = Depends(asker)) -> Any:
            if request.session_id is not None:
                raise ConfigurationError("Session context is supported by /ask only")
            if request.request_id is not None:
                raise ConfigurationError("request_id is supported by /ask only")
            if request.tools:
                raise ConfigurationError("Use /ask or /tools for live data")
            return await execute(
                lambda rag: [
                    asdict(hit)
                    for hit in rag.retrieve(request.question, filters=request.filters, scope=scope)
                ]
            )

    if cfg.generation.enabled:

        @app.post("/ask")
        async def ask(request: QueryRequest, scope: Any = Depends(asker)) -> Any:
            return await execute(
                lambda rag: asdict(
                    rag.ask(
                        request.question,
                        filters=request.filters,
                        scope=scope,
                        tool_calls=request.tools,
                        session_id=request.session_id,
                        request_id=request.request_id,
                    )
                )
            )

        @app.post("/requests/{request_id}/resume")
        async def resume(request_id: str, scope: Any = Depends(asker)) -> Any:
            return await execute(lambda rag: asdict(rag.resume(request_id, scope=scope)))

    if cfg.live_data.enabled:

        @app.post("/tools/{name}")
        async def tool(name: str, request: ToolRequest, scope: Any = Depends(asker)) -> Any:
            return await execute(lambda rag: rag.query_tool(name, request.parameters, scope=scope))

    if cfg.monitoring.enabled:

        @app.get("/metrics")
        async def metrics(scope: Any = Depends(asker)) -> Any:
            return await execute(lambda rag: rag.metrics(scope=scope))

    if cfg.feedback.enabled:

        @app.post("/feedback")
        async def feedback(request: FeedbackInput, scope: Any = Depends(asker)) -> Any:
            return {"feedback_id": await execute(lambda rag: rag.submit_feedback(request, scope=scope))}

    if cfg.sessions.enabled:

        @app.get("/sessions/{session_id}")
        async def history(session_id: str, scope: Any = Depends(asker)) -> Any:
            return {"turns": await execute(lambda rag: rag.history(session_id, scope=scope))}

        @app.delete("/sessions/{session_id}")
        async def delete_session(session_id: str, scope: Any = Depends(asker)) -> Any:
            await execute(lambda rag: rag.delete_session(session_id, scope=scope))
            return {"deleted": True}

    if cfg.api.documents.enabled:
        folder = base / cfg.api.documents.folder

        @app.post("/documents")
        async def add_document(request: IngestRequest) -> Any:
            """source.type says how the file is sent: path, base64, url or text."""
            return await execute(lambda rag: rag.ingest_document(request, scope=scope, folder=folder))

        @app.post("/documents/upload")
        async def upload_document(file: Any = File(...), options: str = Form("{}")) -> Any:
            """The file as a form upload. `options` is JSON with the other fields of /documents."""
            if not getattr(file, "filename", None):
                raise ConfigurationError("The form field file must be a file with a name")
            try:
                given = validated(IngestOptions, json.loads(options))
            except ValueError:
                raise ConfigurationError("The form field options must be JSON") from None
            source = BytesSource(filename=Path(file.filename).name[-255:], data=await file.read())
            sent = BytesRequest(source=source, **dict(given))
            return await execute(lambda rag: rag.ingest_document(sent, scope=scope))

        @app.delete("/documents/{document_id:path}")
        async def delete_document(document_id: str) -> Any:
            await execute(lambda rag: rag.delete(document_id, scope=scope))
            return {"deleted": True}

    return app
