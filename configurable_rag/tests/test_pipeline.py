from __future__ import annotations

import pytest
from conftest import ScriptedGateway, evaluation

from configurable_rag import Config, Rag
from configurable_rag.errors import GuardrailBlocked


def configured(corpus: Rag, **overrides: dict) -> Config:
    data = corpus.config.model_dump()
    data.update(
        {
            "models": {n: {"model": "openai/" + n} for n in ("primary", "judge", "advanced")},
            "generation": {"enabled": True, "model": "primary"},
        }
    )
    data.update(overrides)
    return Config.model_validate(data)


def test_answer_without_optional_quality_calls(corpus: Rag) -> None:
    gateway = ScriptedGateway(["20 days [S1]"])
    rag = Rag(configured(corpus), corpus.base, store=corpus.store, gateway=gateway)
    result = rag.ask("annual leave", scope={"tenant": "A"})
    assert result.status == "answered" and result.assessment is None and result.model_calls == 1
    assert gateway.aliases == ["primary"]


def test_low_support_escalates_and_rechecks(corpus: Rag) -> None:
    wrong, right = "99 days [S1]", "20 days [S1]"
    gateway = ScriptedGateway([wrong, evaluation(wrong, False), right, evaluation(right)])
    cfg = configured(
        corpus,
        confidence={"enabled": True, "evaluator_model": "judge"},
        escalation={"enabled": True, "model": "advanced"},
    )
    answer = Rag(cfg, corpus.base, store=corpus.store, gateway=gateway).ask(
        "annual leave", scope={"tenant": "A"}
    )
    assert answer.status == "answered" and answer.model == "advanced"
    assert gateway.aliases == ["primary", "judge", "advanced", "judge"]
    assert any(t["event"] == "quality_escalation" for t in answer.trace)


def test_low_completeness_also_escalates(corpus: Rag) -> None:
    answer = "20 days [S1]"
    gateway = ScriptedGateway([answer, evaluation(answer, addressed=False), answer, evaluation(answer)])
    cfg = configured(
        corpus,
        confidence={"enabled": True, "evaluator_model": "judge"},
        escalation={"enabled": True, "model": "advanced"},
    )
    assert (
        Rag(cfg, corpus.base, store=corpus.store, gateway=gateway)
        .ask("annual leave", scope={"tenant": "A"})
        .model
        == "advanced"
    )


@pytest.mark.parametrize(
    "judge",
    [
        "not json",
        '{"claims":[],"requirements":[]}',
        '{"claims":[{"claim":"20 days","supported":"true","sources":["S1"]}],"requirements":[]}',
    ],
)
def test_invalid_judge_never_passes(corpus: Rag, judge: str) -> None:
    gateway = ScriptedGateway(["20 days [S1]", judge])
    cfg = configured(
        corpus,
        confidence={"enabled": True, "evaluator_model": "judge"},
        escalation={"enabled": True, "model": "advanced"},
    )
    result = Rag(cfg, corpus.base, store=corpus.store, gateway=gateway).ask("leave", scope={"tenant": "A"})
    assert result.status == "not_assessed" and "20 days" not in result.answer
    assert gateway.aliases == ["primary", "judge"]


def test_citation_to_unknown_source_rejected(corpus: Rag) -> None:
    gateway = ScriptedGateway(["20 days [S999]"])
    result = Rag(configured(corpus), corpus.base, store=corpus.store, gateway=gateway).ask(
        "leave", scope={"tenant": "A"}
    )
    assert result.status == "insufficient_evidence"


def test_no_evidence_no_model_call(corpus: Rag) -> None:
    gateway = ScriptedGateway([])
    result = Rag(configured(corpus), corpus.base, store=corpus.store, gateway=gateway).ask(
        "astronomy", scope={"tenant": "A"}
    )
    assert result.status == "insufficient_evidence" and result.model_calls == 0


def test_call_budget_includes_judge(corpus: Rag) -> None:
    gateway = ScriptedGateway(["20 days [S1]"])
    cfg = configured(
        corpus, confidence={"enabled": True, "evaluator_model": "judge"}, limits={"max_total_model_calls": 1}
    )
    result = Rag(cfg, corpus.base, store=corpus.store, gateway=gateway).ask("leave", scope={"tenant": "A"})
    assert result.status == "not_assessed" and result.model_calls == 1


def test_local_guardrail_does_not_fallback(corpus: Rag) -> None:
    cfg = configured(corpus, guardrails={"enabled": True, "blocked_patterns": ["secret"]})
    gateway = ScriptedGateway([])
    with pytest.raises(GuardrailBlocked):
        Rag(cfg, corpus.base, store=corpus.store, gateway=gateway).ask("secret", scope={"tenant": "A"})
    assert not gateway.aliases


def test_retrieval_recovery_preserves_scope(corpus: Rag) -> None:
    cfg = configured(corpus, retrieval={"enabled": True, "recovery": {"enabled": True, "model": "primary"}})
    gateway = ScriptedGateway(["annual leave"])
    hits = Rag(cfg, corpus.base, store=corpus.store, gateway=gateway).retrieve(
        "vacation", scope={"tenant": "A"}
    )
    assert hits and all(h.chunk.metadata["tenant"] == "A" for h in hits)


def test_injected_backend_cannot_leak_scope(corpus: Rag) -> None:
    hits = corpus.retrieve("leave", scope={"tenant": "B"})

    class BadStore:
        def search(self, *args):
            return hits

    from configurable_rag.errors import AccessDenied

    with pytest.raises(AccessDenied):
        Rag(corpus.config, store=BadStore()).retrieve("leave", scope={"tenant": "A"})
