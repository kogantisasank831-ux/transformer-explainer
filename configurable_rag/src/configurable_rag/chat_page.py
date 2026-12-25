"""A chat page to try the package on this computer: `rag chat`.

It is not a website for others. The package has no logins, so the page cannot know who is typing. Therefore:

- It listens on this computer only, and no setting changes that.
- The person it asks as is chosen in the terminal, by somebody who can read .env anyway. The page cannot change it.
- Every start makes a new key. It is in the address that the terminal prints, so that other users of this computer
  and other websites in the same browser cannot ask.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import webbrowser
from pathlib import Path
from typing import Any

from . import __version__
from .adapters.common import optional
from .api import BodyLimit, Service, refused
from .config import Config, Strict
from .errors import AccessDenied, FeatureDisabled, RagError
from .filters import combine, may_see

PAGE = Path(__file__).with_name("chat_page.html")
HOST = "127.0.0.1"


class ChatQuestion(Strict):
    question: str
    session_id: str | None = None


def who_asks(cfg: Config, scope: dict[str, Any], chosen: dict[str, Any]) -> dict[str, Any]:
    """The trusted scope of every question. Refuses at the start what would fail at each question."""
    if not cfg.access.enabled:
        scope = {**scope, **chosen}
    else:  # as in the API, a name that stands for all callers is nobody's name
        scope = {**{key: value for key, value in scope.items() if key != cfg.access.user}, **chosen}
        if cfg.access.user not in scope:
            raise AccessDenied("Documents have lists of people. Say who asks: rag chat --user NAME")
        may_see(cfg.access, scope)
    if cfg.sessions.enabled and any(not scope.get(key) for key in cfg.sessions.scope_fields):
        raise AccessDenied(f"Chats need a value for {', '.join(cfg.sessions.scope_fields)}: use --scope")
    if cfg.retrieval.enabled:
        combine(cfg.metadata, scope)
    return scope


def policy(page: str) -> str:
    """Only the page's own script and style run, and it can only talk to this server."""

    def own(tag: str) -> str:
        text = re.search(rf"<{tag}>(.*?)</{tag}>", page, re.DOTALL)
        assert text is not None
        return f"'sha256-{base64.b64encode(hashlib.sha256(text[1].encode()).digest()).decode()}'"

    return (
        f"default-src 'none'; img-src data:; script-src {own('script')}; style-src {own('style')}; connect-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )


def create_chat_app(cfg: Config, base: Path, scope: dict[str, Any], key: str) -> Any:
    optional("fastapi", "api")
    from fastapi import Depends, FastAPI, HTTPException
    from fastapi.responses import HTMLResponse
    from fastapi.security import HTTPBearer
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    if not cfg.chat_page.enabled:
        raise FeatureDisabled("The chat page is off: see RAG_CHAT_PAGE_ENABLED")
    if cfg.context_files.enabled:
        from .context_files import read

        read(cfg, base)  # say at the start what is missing, not at the first question
    service, page = Service(cfg, base), PAGE.read_text(encoding="utf-8")
    headers = {
        "Content-Security-Policy": policy(page),
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    }

    def authenticate(credentials: Any = Depends(HTTPBearer(auto_error=True))) -> None:
        if not hmac.compare_digest(credentials.credentials.encode(), key.encode()):
            raise HTTPException(401, "Invalid key")

    app = FastAPI(title="RAG chat", version=__version__, lifespan=service.lifespan, openapi_url=None)
    app.add_exception_handler(RagError, refused)
    app.add_middleware(BodyLimit, limit=4 * cfg.limits.max_question_chars + 10_000, key=key)
    # Another website could give its own name the address of this computer.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])

    @app.get("/")
    def show() -> HTMLResponse:
        return HTMLResponse(page, headers=headers)  # holds nothing secret, so it needs no key

    @app.get("/about", dependencies=[Depends(authenticate)])
    def about() -> dict[str, Any]:
        return {
            "person": str(scope[cfg.access.user]) if cfg.access.enabled else None,
            "remembers": cfg.sessions.enabled,
            "max_question_chars": cfg.limits.max_question_chars,
        }

    @app.post("/ask", dependencies=[Depends(authenticate)])
    async def ask(request: ChatQuestion) -> Any:
        return await service.stream(request.question, scope=scope, session_id=request.session_id)

    return app


def serve(cfg: Config, base: Path, chosen: dict[str, Any], port: int | None, browser: bool) -> None:
    uvicorn = optional("uvicorn", "api")
    key, port = secrets.token_urlsafe(32), port or cfg.chat_page.port
    app = create_chat_app(cfg, base, who_asks(cfg, cfg.api.trusted_scope, chosen), key)
    # Behind the #, so that the browser never sends it and no log contains it.
    address = f"http://{HOST}:{port}/#{key}"

    class Server(uvicorn.Server):  # type: ignore[name-defined,misc]
        async def startup(self, sockets: Any = None) -> None:
            await super().startup(sockets)
            if self.started:
                print(f"Chat page, for this computer only: {address}\nStop it with Ctrl+C.", flush=True)
                if browser:
                    webbrowser.open(address)

    Server(uvicorn.Config(app, host=HOST, port=port, log_level="warning")).run()
