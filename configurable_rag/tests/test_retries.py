"""Search again when no result is good enough, and write again when the answer misses the question."""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import ScriptedGateway
from pydantic import ValidationError
from test_pipeline import configured
from test_question_routing import ALICE, make, route  # noqa: F401
from test_settings import FILLED, clean_environment, folder  # noqa: F401

from configurable_rag import Rag, load_config
from configurable_rag.config import Config, RetrievalScoring
from configurable_rag.errors import ConfigurationError, IntegrationError
from configurable_rag.models import Budget
from configurable_rag.scoring import gives_logits, score_hits
from configurable_rag.streaming import waits_for
from configurable_rag.types import Chunk, Hit

A = {"tenant": "A"}


class Seen(ScriptedGateway):
    def __init__(self, *responses: Any) -> None:
        super().__init__(list(responses))
        self.asked: list[dict[str, Any]] = []

    def call(self, alias: str, messages: Any, budget: Any) -> Any:
        self.asked.append(json.loads(messages[1]["content"]))
        return super().call(alias, messages, budget)


def grades(*scores: float) -> str:
    return json.dumps({"scores": [{"id": n, "score": score} for n, score in enumerate(scores, 1)]})


def fits(score: float, reason: str = "") -> str:
    return json.dumps({"score": score, "reason": reason})


def rag(corpus: Rag, *responses: Any, tries: int = 3, **more: Any) -> Rag:
    recovery = {"enabled": True, "model": "primary", "max_attempts": tries}
    sections = {
        "retrieval": {"enabled": True, "recovery": recovery},
        "retrieval_scoring": {
            "enabled": True,
            "method": "llm_relevance",
            "model": "judge",
            "threshold": 0.5,
        },
        **more,
    }
    return Rag(configured(corpus, **sections), corpus.base, store=corpus.store, gateway=Seen(*responses))


def recoveries(answer: Any) -> list[dict[str, Any]]:
    return [event for event in answer.trace if event["event"] == "retrieval_recovery"]


# Searching again


def test_a_weak_result_is_searched_again_in_other_words(corpus: Rag) -> None:
    app = rag(corpus, grades(0.2), "leave approval", grades(0.3), "annual days", grades(0.9), "20 days [S1]")
    answer = app.ask("leave", scope=A)
    assert answer.status == "answered" and len(recoveries(answer)) == 2
    assert app.gateway.aliases == ["judge", "primary", "judge", "primary", "judge", "primary"]
    # Every rewrite knows what was tried, and every result is judged by the question itself.
    assert app.gateway.asked[3]["tried"] == ["leave", "leave approval"]
    assert app.gateway.asked[4]["question"] == "leave"
    assert answer.sources[0]["confidence_score"] == 0.9


def test_after_the_last_try_nothing_is_guessed(corpus: Rag) -> None:
    app = rag(corpus, grades(0.2), "annual leave", grades(0.2), tries=1)
    answer = app.ask("leave", scope=A)
    assert answer.status == "insufficient_evidence" and app.gateway.responses == []


@pytest.mark.parametrize("text,reason", [(" LEAVE ", "repeated_query"), (" ", "unusable_query")])
def test_a_useless_rewrite_ends_the_tries(corpus: Rag, text: str, reason: str) -> None:
    answer = rag(corpus, grades(0.2), text).ask("leave", scope=A)
    assert answer.status == "insufficient_evidence" and recoveries(answer)[0]["reason"] == reason


def test_a_good_result_costs_no_second_search(corpus: Rag) -> None:
    app = rag(corpus, grades(0.5), "20 days [S1]")
    assert app.ask("leave", scope=A).status == "answered" and app.gateway.aliases == ["judge", "primary"]


def test_results_of_all_tries_are_kept_best_first(corpus: Rag, tmp_path: Path) -> None:
    path = tmp_path / "other.txt"
    path.write_text("Holidays are booked in the portal.")
    corpus.ingest(path, metadata={"year": 2026}, scope=A, document_id="other")
    recovery = {"enabled": True, "model": "primary", "max_attempts": 1, "min_hits": 2}
    app = rag(corpus, grades(0.6), "holidays", grades(0.8), retrieval={"enabled": True, "recovery": recovery})
    assert [hit.confidence_score for hit in app.retrieve("leave", scope=A)] == [0.8, 0.6]


# Who judges


def hits(*scores: float) -> list[Hit]:
    return [Hit(Chunk(str(n), "d", f"text {n}", "f"), s, "x", rerank_score=s) for n, s in enumerate(scores)]


def judged(method: str, found: list[Hit], gateway: Any = None, **more: Any) -> list[Hit]:
    cfg = RetrievalScoring(enabled=True, method=method, model="judge", threshold=0.5)
    return score_hits(cfg, "q", found, gateway, Budget(9, math.inf), {}, **more)


def test_the_ai_grades_many_results_in_one_call() -> None:
    gateway = Seen(grades(*[0.6] * 20), grades(0.9))
    found = judged("llm_relevance", hits(*[1.0] * 21), gateway)
    assert len(found) == 21 and found[0].chunk.id == "20" and len(gateway.aliases) == 2
    assert judged("llm_relevance", [], Seen()) == []


@pytest.mark.parametrize(
    "reply", ["no", grades(0.5), grades(0.5, 2), '{"scores":[{"id":1,"score":1},{"id":1,"score":1}]}']
)
def test_unusable_grades_never_pass(reply: str) -> None:
    with pytest.raises(IntegrationError):
        judged("llm_relevance", hits(1, 1), Seen(reply))


def test_the_reranker_score_is_brought_to_0_to_1() -> None:
    assert [hit.confidence_score for hit in judged("reranker", hits(0.4, 0.7))] == [0.7]
    found = judged("reranker", hits(-3.0, 4.0), logits=True)
    assert len(found) == 1 and found[0].confidence_score == pytest.approx(0.982, abs=0.001)

    class Identity: ...

    class Sigmoid: ...

    assert gives_logits(SimpleNamespace(activation_fn=Identity()))
    assert gives_logits(SimpleNamespace(default_activation_function=Identity()))
    assert not gives_logits(SimpleNamespace(activation_fn=Sigmoid())) and not gives_logits(None)


def test_similarity_and_keyword_scores() -> None:
    vectors = [[1.0, 0.0], [1.0, 0.1], [0.0, 1.0], [-1.0, 0.0]]
    embedder = SimpleNamespace(encode=lambda texts, budget: vectors)
    found = judged("similarity", hits(1, 1, 1), embedder=embedder)
    assert [hit.chunk.id for hit in found] == ["0"] and found[0].confidence_score > 0.99
    assert [hit.confidence_score for hit in judged("raw", hits(0.1, 7.5))] == [7.5]


# Writing again


def answering(corpus: Rag, *responses: Any, tries: int = 3, **more: Any) -> Rag:
    cfg = configured(
        corpus,
        confidence={"enabled": True, "method": "relevance", "evaluator_model": "judge"},
        escalation={"enabled": True, "model": "primary", "max_attempts": tries},
        **more,
    )
    return Rag(cfg, corpus.base, store=corpus.store, gateway=Seen(*responses))


def test_an_answer_to_another_question_is_written_again(corpus: Rag) -> None:
    app = answering(
        corpus,
        *("Ask a manager [S1]", fits(0.1, "It does not name the days")),
        *("Leave exists [S1]", fits(0.2)),
        *("Rules apply [S1]", fits(0.3)),
        *("20 days [S1]", fits(0.9)),
    )
    answer = app.ask("How many days of leave?", scope=A)
    assert answer.status == "answered" and answer.answer.startswith("20 days")
    assert answer.assessment.relevance == 0.9 and answer.assessment.support is None
    assert "evidence" not in app.gateway.asked[1]  # a cheap check: only question and answer
    second = app.gateway.asked[2]
    assert second["rejected_answer"] == "Ask a manager [S1]"
    assert second["revision_feedback"][0] == "It does not name the days"
    assert "rejected_answer" not in app.gateway.asked[0]


def test_an_answer_that_never_fits_is_withheld(corpus: Rag) -> None:
    app = answering(corpus, *["Ask a manager [S1]", fits(0.1)] * 2, tries=1)
    answer = app.ask("How many days of leave?", scope=A)
    assert answer.status == "insufficient_evidence" and "did not answer the question" in answer.answer
    assert "manager" not in answer.answer and app.gateway.responses == []


@pytest.mark.parametrize("reply", ["no", fits(2)])
def test_an_unusable_check_withholds_the_answer(corpus: Rag, reply: str) -> None:
    assert answering(corpus, "20 days [S1]", reply).ask("leave", scope=A).status == "not_assessed"


def test_an_answer_without_sources_is_refused_even_when_it_fits(corpus: Rag) -> None:
    answer = answering(corpus, *["20 days", fits(1)] * 2, tries=1).ask("leave", scope=A)
    assert answer.status == "insufficient_evidence" and "quality was inadequate" in answer.answer


def test_tries_stop_at_the_limit_of_model_calls(corpus: Rag) -> None:
    app = answering(corpus, *["No [S1]", fits(0)] * 4, limits={"max_total_model_calls": 4})
    assert app.ask("leave", scope=A).status == "budget_exhausted"


def test_answers_from_model_knowledge_are_checked_too(make: Any) -> None:  # noqa: F811
    app = make(
        *(route("knowledge"), "A pump.", fits(0.1), "A purchase order.", fits(0.9)),
        routes={"knowledge": {"description": "x", "use": ["model"]}},
        confidence={"enabled": True, "method": "relevance", "evaluator_model": "ai"},
        escalation={"enabled": True, "model": "ai"},
    )
    answer = app.ask("What is a PO?", scope=ALICE)
    assert answer.status == "answered" and answer.answer.startswith("A purchase order.")
    # The words wait for this check, also on a route without sources.
    assert "answer check" in waits_for(app.config, knowledge=True)


# Settings

BASE = {
    "RAG_POSTGRES_URL": FILLED["RAG_POSTGRES_URL"],
    "RAG_AI_MODEL": "openai/a",
    "RAG_SEARCH_ENABLED": "true",
}
RERANK = {"RAG_RERANKING_ENABLED": "true", "RAG_RERANKING_MODEL": "r"}
EMBED = {
    "RAG_EMBEDDING_ENABLED": "true",
    "RAG_EMBEDDING_MODEL": "openai/e",
    "RAG_EMBEDDING_DIMENSIONS": "8",
}


def load(tmp_path: Path, **values: str) -> Config:
    return load_config(folder(tmp_path / "x", **{**BASE, **values}))


def test_everything_is_off_by_default_and_tries_once(tmp_path: Path) -> None:
    cfg = load(tmp_path)
    assert not (cfg.retrieval_scoring.enabled or cfg.retrieval.recovery.enabled)
    assert not (cfg.confidence.enabled or cfg.escalation.enabled)
    assert cfg.retrieval.recovery.max_attempts == cfg.escalation.max_attempts == 1


@pytest.mark.parametrize(
    "judge,method,more",
    [
        ("ai", "llm_relevance", {}),
        ("reranker", "reranker", RERANK),
        ("similarity", "similarity", EMBED),
        ("keyword", "raw", {}),
        ("keyword", "raw", {**EMBED, "RAG_SEARCH_METHOD": "keyword"}),
    ],
)
def test_the_user_chooses_the_judge(judge: str, method: str, more: Any, tmp_path: Path) -> None:
    on = {
        "RAG_RELEVANCE_SCORING_ENABLED": "true",
        "RAG_RELEVANCE_METHOD": judge,
        "RAG_RELEVANCE_MIN_SCORE": "0.4",
        "RAG_QUERY_REWRITE_ENABLED": "true",
        "RAG_QUERY_REWRITE_ATTEMPTS": "3",
    }
    cfg = load(tmp_path, **on, **more)
    assert cfg.retrieval_scoring.method == method and cfg.retrieval_scoring.threshold == 0.4
    assert cfg.retrieval.recovery.max_attempts == 3 and cfg.retrieval.recovery.model == "ai"


@pytest.mark.parametrize(
    "values,message",
    [
        ({"RAG_RELEVANCE_METHOD": "reranker"}, "reranking_enabled"),
        ({"RAG_RELEVANCE_METHOD": "similarity"}, "embedding_enabled"),
        ({"RAG_RELEVANCE_METHOD": "keyword", **EMBED}, "search_method"),
        ({"RAG_RELEVANCE_MIN_SCORE": "7"}, "between 0 and 1"),
        ({"RAG_RELEVANCE_SCORING_ENABLED": "false", "RAG_RELEVANCE_MIN_SCORE": "0.5"}, "to be on"),
    ],
)
def test_a_judge_that_cannot_work_is_named(values: Any, message: str, tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError) as caught:
        load(tmp_path, **{"RAG_RELEVANCE_SCORING_ENABLED": "true", **values})
    said = str(caught.value)
    assert message in said or message.upper() in said


def test_writing_again_needs_no_second_model(tmp_path: Path, corpus: Rag) -> None:
    on = {
        "RAG_ANSWER_CHECK_ENABLED": "true",
        "RAG_ANSWER_CHECK_METHOD": "relevance",
        "RAG_ESCALATION_ENABLED": "true",
        "RAG_ESCALATION_ATTEMPTS": "3",
    }
    cfg = load(tmp_path, **on)
    assert cfg.confidence.method == "relevance" and cfg.escalation.max_attempts == 3
    assert cfg.escalation.model == "ai"
    with pytest.raises(ConfigurationError):
        load(tmp_path, **{**on, "RAG_ESCALATION_ATTEMPTS": "4"})
    with pytest.raises(ValidationError, match="similarity scoring requires embeddings"):
        configured(corpus, retrieval_scoring={"enabled": True, "method": "similarity"})
