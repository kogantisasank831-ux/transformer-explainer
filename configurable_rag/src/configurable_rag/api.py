"""Optional authenticated API. Only explicitly enabled operations are mounted."""

from __future__ import annotations

import hmac
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import __version__
from .adapters.common import env, optional
from .config import Condition, Group, Strict, load_config, locate
from .errors import AccessDenied, Busy, ConfigurationError, FeatureDisabled, GuardrailBlocked, RagError
from .pipeline import Rag, ToolCall
from .tracking import FeedbackInput, create_tracking


class QueryRequest(Strict):
    question: str
    filters: Condition | Group | None = None
    tools: list[ToolCall] | None = None
    session_id: str | None = None
    request_id: str | None = None


class ToolRequest(Strict):
    parameters: dict[str, Any]


def create_app(config_path: str | Path | None = None) -> Any:
    optional("fastapi", "api")
    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.responses import JSONResponse
    from fastapi.security import HTTPBearer
    from starlette.concurrency import run_in_threadpool

    cfg, base = load_config(config_path), locate(config_path)[0]
    if not cfg.api.enabled:
        raise FeatureDisabled("API is disabled")
    expected_key = env(cfg.api.api_key_env)
    security = HTTPBearer(auto_error=True)
    scope = cfg.api.trusted_scope
    from .filters import combine

    if cfg.retrieval.enabled:
        combine(cfg.metadata, scope)

    def authenticate(credentials: Any = Depends(security)) -> None:
        if not hmac.compare_digest(credentials.credentials.encode(), expected_key.encode()):
            raise HTTPException(401, "Invalid API credentials")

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

    @app.exception_handler(RagError)
    async def error_handler(request: Any, exc: RagError) -> JSONResponse:
        if isinstance(exc, Busy):
            return JSONResponse(
                status_code=429, content={"error": "Busy", "message": str(exc)}, headers={"Retry-After": "1"}
            )
        status = (
            403
            if isinstance(exc, (AccessDenied, GuardrailBlocked))
            else (422 if isinstance(exc, (ConfigurationError, FeatureDisabled)) else 503)
        )
        return JSONResponse(status_code=status, content={"error": type(exc).__name__, "message": str(exc)})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    if cfg.retrieval.enabled:

        @app.post("/retrieve")
        async def retrieve(request: QueryRequest) -> Any:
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
        async def ask(request: QueryRequest) -> Any:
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
        async def resume(request_id: str) -> Any:
            return await execute(lambda rag: asdict(rag.resume(request_id, scope=scope)))

    if cfg.live_data.enabled:

        @app.post("/tools/{name}")
        async def tool(name: str, request: ToolRequest) -> Any:
            return await execute(lambda rag: rag.query_tool(name, request.parameters, scope=scope))

    if cfg.monitoring.enabled:

        @app.get("/metrics")
        async def metrics() -> Any:
            return await execute(lambda rag: rag.metrics(scope=scope))

    if cfg.feedback.enabled:

        @app.post("/feedback")
        async def feedback(request: FeedbackInput) -> Any:
            return {"feedback_id": await execute(lambda rag: rag.submit_feedback(request, scope=scope))}

    if cfg.sessions.enabled:

        @app.get("/sessions/{session_id}")
        async def history(session_id: str) -> Any:
            return {"turns": await execute(lambda rag: rag.history(session_id, scope=scope))}

        @app.delete("/sessions/{session_id}")
        async def delete_session(session_id: str) -> Any:
            await execute(lambda rag: rag.delete_session(session_id, scope=scope))
            return {"deleted": True}

    # Files are ingested by trusted CLI/SDK operators, never arbitrary server paths over HTTP.
    return app
