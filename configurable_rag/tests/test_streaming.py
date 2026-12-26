"""Streaming and the chat page, with the real LiteLLM client and a small HTTP server in place of an AI model."""

from __future__ import annotations

import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import pytest

from configurable_rag import Config, Rag
from configurable_rag.chat_page import create_chat_app, who_asks
from configurable_rag.check import check, extras
from configurable_rag.errors import AccessDenied, FeatureDisabled, GuardrailBlocked
from configurable_rag.streaming import Progress, waits_for

pytest.importorskip("litellm")
pytest.importorskip("fastapi")

LIMIT = object()  # the answer reaches max_tokens here
CUT = object()  # the server ends the answer here, without an error
BREAK = object()  # the server drops the connection here
GOOD = ["Employees ", "get ", "20 days ", "[S1]."]
KEY = {"Authorization": "Bearer secret"}


class Model:
    """Each question takes the next reply: a list of pieces."""

    def __init__(self) -> None:
        self.replies: list[list[Any]] = []
        self.requests: list[dict[str, Any]] = []
        self.gate: threading.Event | None = None  # waits before the second piece
        self.pause = 0.0  # seconds before the second piece


@pytest.fixture
def model(monkeypatch: Any) -> Iterator[Model]:
    state = Model()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # as real providers: a dropped connection differs from the end

        def log_message(self, *args: Any) -> None:
            pass

        def do_POST(self) -> None:
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state.requests.append(request)
            pieces = state.replies.pop(0)
            end = "length" if LIMIT in pieces else "stop"
            pieces = [piece for piece in pieces if piece is not LIMIT]
            usage = {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12}
            base = {"id": "x", "created": 1, "model": request["model"]}
            self.send_response(200)
            if not request.get("stream"):
                message = {"role": "assistant", "content": "".join(pieces)}
                choices = [{"index": 0, "message": message, "finish_reason": end}]
                body = {**base, "object": "chat.completion", "choices": choices, "usage": usage}
                encoded = json.dumps(body).encode()
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)
                return
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()

            def write(text: str) -> None:
                self.wfile.write(f"{len(text.encode()):x}\r\n{text}\r\n".encode())
                self.wfile.flush()

            def send(delta: dict[str, Any] | None, finish: str | None = None, **more: Any) -> None:
                choices = [] if delta is None else [{"index": 0, "delta": delta, "finish_reason": finish}]
                body = {**base, "object": "chat.completion.chunk", "choices": choices, **more}
                write(f"data: {json.dumps(body)}\n\n")

            for number, piece in enumerate(pieces):
                if number == 1 and state.gate is not None:
                    state.gate.wait(10)
                if number == 1:
                    time.sleep(state.pause)
                if piece is CUT:
                    write("data: [DONE]\n\n")
                    write("")
                    return
                if piece is BREAK:
                    self.close_connection = True
                    return
                send({"role": "assistant", "content": piece})
            send({}, end)
            send(None, usage=usage)
            write("data: [DONE]\n\n")
            write("")

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("TEST_LLM_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("TEST_KEY", "secret")
    yield state
    if state.gate is not None:
        state.gate.set()
    server.shutdown()
    server.server_close()


def settings(**more: Any) -> Config:
    connection = {"api_base_env": "TEST_LLM_URL"}
    return Config.model_validate(
        {
            "models": {name: {"model": f"openai/{name}", **connection} for name in ("ai", "backup", "judge")},
            "generation": {"enabled": True, "model": "ai", "require_citations": False},
            "context_files": {"enabled": True},
            "streaming": {"enabled": True},
            "chat_page": {"enabled": True},
            "api": {"enabled": True, "api_key_env": "TEST_KEY"},
            **more,
        }
    )


SOURCED = {"generation": {"enabled": True, "model": "ai"}}  # sources are required, as by default
EARLY = {"streaming": {"enabled": True, "before_source_check": True}}
JUDGE = {"enabled": True, "evaluator_model": "judge"}
RAILS = {"enabled": True, "stages": ["answer"]}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "context").mkdir()
    (tmp_path / "context" / "leave.md").write_text("Employees get 20 days of leave.", encoding="utf-8")
    return tmp_path


def follow(cfg: Config, base: Path, question: str = "How much leave?") -> tuple[Any, list[dict[str, Any]]]:
    seen: list[dict[str, Any]] = []
    with Rag(cfg, base) as rag:
        try:
            return rag.ask(question, on_event=seen.append), seen
        except GuardrailBlocked as exc:
            return exc, seen


def words(seen: list[dict[str, Any]]) -> list[str]:
    return [event.get("text", "DISCARD") for event in seen if event["type"] != "step"]


def test_words_and_steps_arrive_in_order(model: Model, folder: Path) -> None:
    model.replies = [GOOD]
    answer, seen = follow(settings(), folder)
    assert words(seen) == GOOD and answer.answer == "".join(GOOD) and answer.status == "answered"
    assert [e["step"] for e in seen if e["type"] == "step"] == [
        "understand",
        "plan",
        "gather",
        "write",
        "check",
    ]
    usage = next(event for event in answer.trace if event["event"] == "model_success")["usage"]
    assert usage["total_tokens"] == 12 and model.requests[0]["stream_options"] == {"include_usage": True}


@pytest.mark.parametrize(
    "more, reply",
    [
        ({**SOURCED}, ["No source ", "here."]),
        ({"guardrails": {**RAILS, "redact_types": ["email"]}}, ["Write to ", "ana@", "example.com"]),
        ({"guardrails": {**RAILS, "redact_patterns": ["secret"]}}, ["The sec", "ret"]),
        ({"guardrails": {**RAILS, "blocked_patterns": ["secret"]}}, ["The sec", "ret"]),
    ],
    ids=["no source", "personal data", "hidden words", "blocked words"],
)
def test_what_a_check_hides_or_refuses_is_never_shown(
    more: dict[str, Any], reply: list[str], model: Model, folder: Path
) -> None:
    early = {} if "generation" in more else EARLY  # it only leaves out the source check
    model.replies = [reply]
    answer, seen = follow(settings(**{**more, **early}), folder)
    assert words(seen) == [] and seen
    assert isinstance(answer, GuardrailBlocked) or "".join(reply) != answer.answer


def test_a_low_score_or_an_ai_rule_is_awaited_too(model: Model, folder: Path) -> None:
    low = json.dumps(
        {
            "claims": [{"claim": "99 days", "supported": False, "sources": ["S1"]}],
            "requirements": [{"requirement": "leave", "addressed": True}],
            "reasons": [],
        }
    )
    model.replies = [["99 days ", "[S1]."], [low]]
    answer, seen = follow(settings(confidence=JUDGE, **EARLY), folder)
    assert answer.status == "insufficient_evidence" and words(seen) == []
    model.replies = [["Something ", "bad."], ['{"unsafe": true, "risk_score": 1}']]
    safety = {**RAILS, "content_safety": {"enabled": True, "model": "judge"}}
    answer, seen = follow(settings(guardrails=safety, **EARLY), folder)
    assert isinstance(answer, GuardrailBlocked) and words(seen) == []


def test_every_check_of_the_answer_is_named() -> None:
    assert waits_for(settings()) == []
    assert waits_for(settings(), knowledge=True) == ["source check"]
    assert waits_for(settings(**SOURCED)) == ["source check"]
    assert waits_for(settings(**SOURCED, **EARLY)) == []
    assert waits_for(settings(confidence=JUDGE)) == ["answer check"]
    assert waits_for(settings(structured_output={"enabled": True, "schema_file": "x"})) == ["JSON format"]
    on_answer = ["guardrails on the answer"]
    own = {"custom": {"pay": {"enabled": True, "prompt": "No pay", "model": "judge"}}}
    assert waits_for(settings(guardrails={**RAILS, **own})) == on_answer
    models = {
        "ai": {"model": "openai/ai", "api_base_env": "TEST_LLM_URL", "guardrails": ["x"]},
    }
    proxy = {"enabled": True, "mode": "litellm_proxy"}
    assert waits_for(settings(guardrails=proxy, models=models)) == on_answer
    question = {"enabled": True, "stages": ["question"], "redact_types": ["email"]}
    assert waits_for(settings(guardrails=question)) == []


def test_an_answer_shown_before_the_source_check_is_taken_back(model: Model, folder: Path) -> None:
    model.replies = [["No source ", "here."], GOOD]
    answer, seen = follow(settings(**SOURCED, **EARLY), folder)
    assert answer.status == "insufficient_evidence" and words(seen) == ["No source ", "here.", "DISCARD"]
    answer, seen = follow(settings(**SOURCED, **EARLY), folder)
    assert answer.status == "answered" and words(seen) == GOOD


@pytest.mark.parametrize("end", [BREAK, CUT], ids=["dropped", "cut"])
def test_a_broken_answer_starts_again_with_the_backup(model: Model, folder: Path, end: object) -> None:
    model.replies = [["Emplo", end], GOOD]
    cfg = settings(fallback={"enabled": True, "models": {"ai": ["backup"]}})
    answer, seen = follow(cfg, folder)
    assert words(seen) == ["Emplo", "DISCARD", *GOOD]
    assert answer.status == "answered" and answer.model == "backup" and answer.model_calls == 2
    model.replies = [["Emplo", end]]
    answer, seen = follow(settings(), folder)
    assert answer.status == "source_unavailable" and words(seen) == ["Emplo", "DISCARD"]


def test_a_slow_answer_stops_at_the_limit(model: Model, folder: Path) -> None:
    model.replies, model.pause = [GOOD], 0.6  # from the first word: preparing the question can be slow too
    answer, seen = follow(settings(limits={"model_timeout_seconds": 0.3}), folder)
    assert answer.status == "source_unavailable" and "DISCARD" in words(seen)


def test_a_word_for_the_program_is_never_shown() -> None:
    seen: list[dict[str, Any]] = []
    progress = Progress(seen.append)
    progress.expect("NEEDS_SOURCES")
    for piece in ("NEEDS", "_SOUR", "CES"):
        progress.text(piece)
    progress.finish()
    progress.discard()
    assert seen == []
    for piece in ("An order NEED", "S care."):
        progress.text(piece)
    progress.finish()
    assert "".join(event["text"] for event in seen) == "An order NEEDS care."


def test_a_listener_that_fails_does_not_stop_the_answer(model: Model, folder: Path) -> None:
    def gone(event: dict[str, Any]) -> None:
        raise OSError("closed")

    model.replies = [GOOD]
    with Rag(settings(), folder) as rag:
        assert rag.ask("How much leave?", on_event=gone).status == "answered"


def test_off_by_default(model: Model, folder: Path) -> None:
    cfg = settings(streaming={}, chat_page={})
    with Rag(cfg, folder) as rag, pytest.raises(FeatureDisabled):
        rag.ask("How much leave?", on_event=print)
    with pytest.raises(FeatureDisabled):
        create_chat_app(cfg, folder, {}, "secret")
    with client(folder, cfg) as api:
        assert api.post("/ask/stream", json={"question": "x"}, headers=KEY).status_code == 404


# Over HTTP


def client(base: Path, cfg: Config) -> Any:
    import yaml
    from fastapi.testclient import TestClient

    from configurable_rag.api import create_app

    (base / "rag.yaml").write_text(
        yaml.safe_dump(cfg.model_dump(mode="json", exclude_defaults=True)), encoding="utf-8"
    )
    return TestClient(create_app(base / "rag.yaml"))


def chat(base: Path, cfg: Config, scope: dict[str, Any] | None = None) -> Any:
    from fastapi.testclient import TestClient

    return TestClient(create_chat_app(cfg, base, scope or {}, "secret"), base_url="http://127.0.0.1:8001")


def received(response: Any) -> list[dict[str, Any]]:
    assert response.headers["content-type"].startswith("text/event-stream")
    return [json.loads(part[6:]) for part in response.text.split("\n\n") if part.startswith("data: ")]


def test_the_api_streams_and_keeps_error_codes(model: Model, folder: Path) -> None:
    cfg = settings(guardrails={"enabled": True, "blocked_patterns": ["salary"]}, confidence=JUDGE)
    with client(folder, cfg) as api:
        assert api.post("/ask/stream", json={"question": "x"}).status_code == 401
        early = api.post("/ask/stream", json={"question": "What salary?"}, headers=KEY)
        assert early.status_code == 403 and early.json()["error"] == "GuardrailBlocked"
        model.replies = [["The salary is 9"]]
        late = received(api.post("/ask/stream", json={"question": "How much?"}, headers=KEY))
        assert late[0] == {"type": "step", "step": "understand"}
        assert late[-1]["type"] == "error" and late[-1]["error"] == "GuardrailBlocked"
        assert "is 9" not in json.dumps(late)
    with client(folder, settings()) as api:
        model.replies = [GOOD]
        good = received(api.post("/ask/stream", json={"question": "How much?"}, headers=KEY))
        assert words(good[:-1]) == GOOD and good[-1]["answer"]["answer"] == "".join(GOOD)


def test_an_unexpected_error_does_not_leak(model: Model, folder: Path, monkeypatch: Any) -> None:
    def broken(self: Any, *args: Any, **kwargs: Any) -> Any:
        kwargs["on_event"]({"type": "step", "step": "write"})
        raise RuntimeError("password=hunter2")

    monkeypatch.setattr(Rag, "ask", broken)
    with client(folder, settings()) as api:
        events = received(api.post("/ask/stream", json={"question": "x"}, headers=KEY))
    assert events[-1]["error"] == "InternalError" and "hunter2" not in json.dumps(events)


def test_a_reader_that_leaves_does_not_lose_the_record(model: Model, folder: Path) -> None:
    import asyncio

    from configurable_rag.api import Service

    model.replies, model.gate = [GOOD], threading.Event()
    service = Service(settings(tracking={"resume_hours": 0}), folder)

    async def leave() -> None:
        async with service.lifespan(None):
            response = await service.stream("How much?", scope={}, request_id="left-early")
            async for line in response.body_iterator:
                if '"text"' in line:
                    break
            await response.body_iterator.aclose()
            model.gate.set()

    asyncio.run(leave())
    with Rag(settings(), folder) as rag:
        assert rag.audit(scope={}, request_id="left-early")[0]["status"] == "answered"


def test_the_chat_page_answers_only_with_its_key_and_address(model: Model, folder: Path) -> None:
    with chat(folder, settings()) as page:
        shown = page.get("/")
        assert shown.status_code == 200 and "secret" not in shown.text
        assert "script-src 'sha256-" in shown.headers["content-security-policy"]
        assert page.get("/about").status_code in (401, 403)
        assert page.post("/ask", json={"question": "x"}).status_code == 401
        wrong = {"Authorization": "Bearer other"}
        assert page.post("/ask", json={"question": "x"}, headers=wrong).status_code == 401
        assert page.get("/", headers={"Host": "evil.example"}).status_code == 400
        assert page.get("/openapi.json").status_code == 404
        model.replies = [GOOD]
        assert words(received(page.post("/ask", json={"question": "x"}, headers=KEY))[:-1]) == GOOD
    with chat(folder, settings(streaming={})) as page:
        model.replies = [GOOD]
        only = received(page.post("/ask", json={"question": "x"}, headers=KEY))
        assert [event["type"] for event in only] == ["answer"]


def test_the_chat_page_cannot_choose_who_asks(model: Model, folder: Path, monkeypatch: Any) -> None:
    cfg = settings(
        access={"enabled": True},
        storage={"enabled": True, "path": "search.db"},
        retrieval={"enabled": True},
        api={"trusted_scope": {"user_id": "api", "tenant": "a"}},
    )
    with pytest.raises(AccessDenied, match="--user"):  # "api" is not a person
        who_asks(cfg, cfg.api.trusted_scope, {})
    with pytest.raises(AccessDenied):
        who_asks(cfg, cfg.api.trusted_scope, {"user_id": "*"})
    scope = who_asks(cfg, cfg.api.trusted_scope, {"user_id": "alice"})
    assert scope == {"user_id": "alice", "tenant": "a"}
    asked: list[Any] = []

    def ask(self: Any, question: str, **options: Any) -> Any:
        asked.append(options["scope"])
        raise AccessDenied("no")

    monkeypatch.setattr(Rag, "ask", ask)
    with chat(folder, cfg, scope) as page:
        assert page.get("/about", headers=KEY).json()["person"] == "alice"
        for name in ("user_id", "user", "scope", "filters"):
            assert page.post("/ask", json={"question": "x", name: "bob"}, headers=KEY).status_code == 422
        page.post("/ask", json={"question": "x"}, headers={**KEY, "X-RAG-User": "bob"})
    assert asked == [scope]


def test_chats_need_somebody(model: Model) -> None:
    sessions = {"enabled": True, "scope_fields": ["user_id"], "rewrite_model": "ai"}
    cfg = settings(sessions=sessions)
    with pytest.raises(AccessDenied, match="user_id"):
        who_asks(cfg, {}, {})
    assert who_asks(cfg, {"user_id": "api"}, {}) == {"user_id": "api"}


def test_the_check_says_why_words_do_not_appear(model: Model, folder: Path) -> None:
    found = {row["part"]: row["message"] for row in check(settings(**SOURCED), folder, models=False)}
    assert found["Streaming"] == "shows the steps; the words wait for: source check"
    assert "rag chat" in found["Chat page"]
    assert "api" in extras(settings(api={}))


logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
