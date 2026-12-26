"""Show an answer while it is made: which step is running, and the words where no check could still refuse them.

Events are plain dictionaries. A listener gets `step`, `text` and `discard`; the API adds `answer` or `error` as the
last one. Text is only a preview: the answer that counts is the one that ask() returns.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Awaitable, Callable

from .config import Config

logger = logging.getLogger(__name__)
Listener = Callable[[dict[str, Any]], None]
QUIET_SECONDS = 15  # then a comment is sent, so that nothing between server and reader closes the connection


def waits_for(config: Config, *, knowledge: bool = False) -> list[str]:
    """The checks that must see the whole answer before a reader may see any of it."""
    rules = config.guardrails
    looks_at_answers = rules.enabled and (
        rules.mode == "litellm_proxy"
        or bool(rules.blocked_patterns or rules.redact_patterns)
        and "answer" in rules.at(rules.patterns_apply_to)
        or bool(rules.redact_types)
        and "answer" in rules.at(rules.redact_types_apply_to)
        or any("answer" in (guard.applies_to or ()) for guard in rules.semantic().values())
    )
    # An answer from what the model knows is refused when it names a source, whatever the settings say.
    names_sources = config.generation.require_citations or knowledge
    checks = {
        "guardrails on the answer": looks_at_answers,
        "answer check": config.confidence.enabled
        and (not knowledge or config.confidence.method == "relevance"),
        "JSON format": config.structured_output.enabled,
        "length limit": config.generation.cut_off_answers == "enforce",
        "source check": names_sources and not config.streaming.before_source_check,
    }
    return [name for name, on in checks.items() if on]


class Progress:
    """Tells a listener what happens in one question."""

    def __init__(self, listener: Listener) -> None:
        self.listener: Listener | None = listener
        self.shown = False  # whether the reader has text of the current draft
        self.held, self.word = "", ""

    def send(self, event: dict[str, Any]) -> None:
        if self.listener is None:
            return
        try:
            self.listener(event)
        except Exception as exc:  # a reader that is gone must not stop the answer from being saved
            logger.warning("progress_listener_failed", extra={"error_type": type(exc).__name__})
            self.listener = None

    def step(self, name: str) -> None:
        self.send({"type": "step", "step": name})

    def discard(self) -> None:
        """Take back the text so far: the model starts again, or the answer was refused."""
        self.held = ""
        if self.shown:
            self.shown = False
            self.send({"type": "discard"})

    def expect(self, word: str) -> None:
        """Never show this word, which is meant for the program and may arrive in pieces."""
        self.word = word

    def text(self, piece: str) -> None:
        self.held += piece
        if self.word and self.word in self.held:
            return
        self._show(len(self.held) - max(0, len(self.word) - 1))

    def finish(self) -> None:
        if not (self.word and self.word in self.held):
            self._show(len(self.held))

    def _show(self, end: int) -> None:
        if end > 0:
            ready, self.held = self.held[:end], self.held[end:]
            self.shown = True
            self.send({"type": "text", "text": ready})


async def events(
    work: Callable[[Listener], Awaitable[dict[str, Any]]],
    failed: Callable[[Exception], dict[str, Any]],
    running: set[Any],
) -> AsyncIterator[str]:
    """Server-sent events of one question. An error before the first event is raised, so it keeps its HTTP status."""
    loop, queue = asyncio.get_running_loop(), asyncio.Queue()  # type: ignore[var-annotated]

    def listen(event: dict[str, Any]) -> None:  # called in the thread that answers
        loop.call_soon_threadsafe(queue.put_nowait, event)

    async def run() -> None:
        try:
            queue.put_nowait({"type": "answer", "answer": await work(listen)})
        except Exception as exc:
            queue.put_nowait(exc)

    # Not tied to the reader: a question that has started is finished and recorded, as without streaming.
    task = asyncio.create_task(run())
    running.add(task)
    task.add_done_callback(running.discard)
    first = await queue.get()
    if isinstance(first, Exception):
        raise first

    async def lines() -> AsyncIterator[str]:
        event = first
        while True:
            if isinstance(event, Exception):
                event = {"type": "error", **failed(event)}
            yield f"data: {json.dumps(event, default=str)}\n\n"
            if event["type"] in ("answer", "error"):
                return
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), QUIET_SECONDS)
                    break
                except TimeoutError:
                    yield ": still working\n\n"

    return lines()
