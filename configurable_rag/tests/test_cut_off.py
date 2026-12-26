"""An answer that reaches max_tokens stops in the middle: withhold it, show it with a note, or do nothing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from conftest import ScriptedGateway
from pydantic import ValidationError
from test_pipeline import configured
from test_settings import FILLED, clean_environment, folder  # noqa: F401
from test_streaming import EARLY, LIMIT, SOURCED, Model, follow, model, settings, words  # noqa: F401

from configurable_rag import Rag, load_config
from configurable_rag.streaming import waits_for
from configurable_rag.types import Assessment, CallResult
from configurable_rag.workflow import CUT_OFF_NOTE

PART = ["Employees get ", "20 days, but", LIMIT]
SHOWN = "Employees get 20 days, but"


@pytest.fixture
def base(tmp_path: Path) -> Path:
    (tmp_path / "context").mkdir()
    (tmp_path / "context" / "leave.md").write_text("Employees get 20 days of leave.", encoding="utf-8")
    return tmp_path


def limited(choice: str | None = None, *, stream: bool = True, **more: Any) -> Any:
    generation = {"enabled": True, "model": "ai", "require_citations": False}
    if choice:
        generation["cut_off_answers"] = choice
    return settings(**{"generation": generation, "streaming": {"enabled": stream}, **more})


class Cut(ScriptedGateway):
    """Every answer with "…" at its end was cut off."""

    def call(self, *args: Any) -> CallResult:
        response = super().call(*args)
        return CallResult(response.text, response.model, cut_off=response.text.endswith("…"))


def ask(corpus: Rag, *responses: str, choice: str, **more: Any) -> tuple[Any, Cut]:
    generation = {"enabled": True, "model": "primary", "cut_off_answers": choice}
    gateway = Cut(list(responses))
    scorers = {"ok": lambda **_: Assessment(1.0, 1.0)}
    cfg = configured(corpus, generation=generation, **more)
    rag = Rag(cfg, corpus.base, store=corpus.store, gateway=gateway, confidence_scorers=scorers)
    return rag.ask("annual leave", scope={"tenant": "A"}), gateway


# With the real LiteLLM and a local server


@pytest.mark.parametrize("stream", [False, True])
def test_a_note_is_the_default(model: Model, base: Path, stream: bool) -> None:  # noqa: F811
    model.replies = [PART]
    answer, seen = (
        follow(limited(stream=stream), base) if stream else (plain(limited(stream=False), base), [])
    )
    assert answer.status == "answered" and answer.cut_off
    assert answer.answer == f"{SHOWN}\n\n{CUT_OFF_NOTE}"
    assert words(seen) == (PART[:2] if stream else [])
    assert any(event["event"] == "answer_cut_off" for event in answer.trace)


@pytest.mark.parametrize("stream", [False, True])
def test_enforce_shows_nothing_of_it(model: Model, base: Path, stream: bool) -> None:  # noqa: F811
    model.replies = [PART]
    cfg = limited("enforce", stream=stream)
    answer, seen = follow(cfg, base) if stream else (plain(cfg, base), [])
    assert answer.status == "cut_off" and answer.cut_off and "20 days" not in answer.answer
    assert words(seen) == []


@pytest.mark.parametrize("stream", [False, True])
def test_ignore_changes_nothing(model: Model, base: Path, stream: bool) -> None:  # noqa: F811
    model.replies = [PART]
    cfg = limited("ignore", stream=stream)
    answer = follow(cfg, base)[0] if stream else plain(cfg, base)
    assert answer.status == "answered" and answer.answer == SHOWN and not answer.cut_off
    assert all(event["event"] != "answer_cut_off" for event in answer.trace)


@pytest.mark.parametrize("choice", ["enforce", "warn"])
def test_a_whole_answer_is_left_alone(model: Model, base: Path, choice: str) -> None:  # noqa: F811
    model.replies = [["All of it."]]
    answer = plain(limited(choice, stream=False), base)
    assert answer.status == "answered" and answer.answer == "All of it." and not answer.cut_off


def test_a_model_that_only_thought_says_why(model: Model, base: Path) -> None:  # noqa: F811
    model.replies = [["", LIMIT]]
    answer = plain(limited(stream=False), base)
    assert answer.status == "source_unavailable"
    assert "max_tokens" in next(e["reason"] for e in answer.trace if e["event"] == "request_failed")


def plain(cfg: Any, base: Path) -> Any:
    with Rag(cfg, base) as rag:
        return rag.ask("How much leave?")


def test_only_enforce_holds_the_words_back() -> None:
    assert waits_for(limited("enforce")) == ["length limit"]
    assert waits_for(limited("warn")) == waits_for(limited("ignore")) == []


# Together with the other checks


def test_enforce_writes_a_shorter_answer_when_that_is_on(corpus: Rag) -> None:
    more = {
        "confidence": {"enabled": True, "method": "custom", "custom_name": "ok"},
        "escalation": {"enabled": True, "model": "advanced"},
    }
    answer, gateway = ask(corpus, "20 days [S1], and…", "20 days [S1]", choice="enforce", **more)
    assert answer.status == "answered" and answer.answer == "20 days [S1]" and not answer.cut_off
    assert gateway.aliases == ["primary", "advanced"]
    answer, _ = ask(corpus, "20 days [S1], and…", "20 [S1], and…", choice="enforce", **more)
    assert answer.status == "cut_off"


def test_an_answer_cut_before_its_source_says_so(corpus: Rag) -> None:
    answer, _ = ask(corpus, "Employees get…", choice="warn")
    assert answer.status == "insufficient_evidence" and answer.cut_off and "cut off" in answer.answer
    answer, _ = ask(corpus, "Employees get…", choice="ignore")
    assert answer.status == "insufficient_evidence" and "cut off" not in answer.answer


def test_cut_json_says_so(corpus: Rag) -> None:
    (corpus.base / "answer.json").write_text('{"type": "object"}', encoding="utf-8")
    output = {"enabled": True, "schema_file": "answer.json"}
    answer, _ = ask(corpus, '{"answer": "20 days…', choice="warn", structured_output=output)
    assert answer.status == "invalid_output" and answer.cut_off and "cut off" in answer.answer


# Settings


@pytest.mark.parametrize("choice", ["enforce", "warn", "ignore"])
def test_the_choice_comes_from_the_settings(tmp_path: Path, choice: str) -> None:
    values = {name: FILLED[name] for name in ("RAG_POSTGRES_URL", "RAG_AI_MODEL")}
    cfg = load_config(folder(tmp_path / "a", **values, RAG_SEARCH_ENABLED="true", RAG_CUT_OFF_ANSWERS=choice))
    assert cfg.generation.cut_off_answers == choice


def test_an_unknown_choice_is_refused() -> None:
    with pytest.raises(ValidationError):
        limited("block")
