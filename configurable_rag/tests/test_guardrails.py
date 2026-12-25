"""Guardrails that the owner chooses, with prompts of their own."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from configurable_rag import Config, Rag
from configurable_rag.config import Guardrails
from configurable_rag.errors import FeatureDisabled, GuardrailBlocked
from configurable_rag.guardrails import Rules
from configurable_rag.models import Budget
from configurable_rag.types import CallResult

ON = {"enabled": True, "model": "judge"}


class Judge:
    """Refuses a text for a rule when the text contains a word listed for it."""

    def __init__(self, **refused: str) -> None:
        self.refused, self.calls = refused, []

    def call(self, alias: str, messages: list[dict[str, Any]], budget: Budget) -> CallResult:
        budget.consume(alias, "test")
        system, user = messages[0]["content"], messages[-1]["content"]
        self.calls.append((alias, system, user))
        if alias != "judge":
            answer = "Rewritten travel question" if "history" in user else "Leave is 20 days [S1]."
            return CallResult(answer, alias)
        text = json.loads(user)["text"].lower()
        rules = [line.split(":")[0][5:] for line in system.splitlines() if line.startswith("Rule ")]

        def decide(rule: str) -> dict[str, Any]:
            unsafe = self.refused.get(rule, "\0") in text
            return {"unsafe": unsafe, "risk_score": 0.9 if unsafe else 0.1}

        value = {rule: decide(rule) for rule in rules} if rules else decide(next(iter(self.refused), ""))
        return CallResult(json.dumps(value), alias)

    def judged(self) -> list[tuple[str, str]]:
        values = [json.loads(user) for alias, _, user in self.calls if alias == "judge"]
        return [(value["stage"], value["text"]) for value in values]

    def close(self) -> None:
        pass


def make(corpus: Rag, judge: Judge, guardrails: dict[str, Any], **more: Any) -> Rag:
    data = corpus.config.model_dump()
    data.update(
        models={"primary": {"model": "openai/a"}, "judge": {"model": "openai/j"}},
        generation={"enabled": True, "model": "primary"},
        guardrails={"enabled": True, **guardrails},
        **more,
    )
    return Rag(Config.model_validate(data), corpus.base, store=corpus.store, gateway=judge)


@pytest.mark.parametrize(
    ("text", "hidden"),
    [
        ("Write to ana.b+x@mail.example.co.uk, please", "Write to [REDACTED], please"),
        ("Pay with 4111 1111 1111 1111 today", "Pay with [REDACTED] today"),
        ("card 4111111111111111.", "card [REDACTED]."),
        ("Call +49 (0)30 1234-5678 now", "Call [REDACTED] now"),
        ("Call 98765 43210 or (555) 123-4567", "Call [REDACTED] or [REDACTED]"),
        ("DE89 3704 0044 0532 0130 00", "[REDACTED]"),
        ("GB82WEST12345698765432 is it", "[REDACTED] is it"),
    ],
)
def test_personal_data_is_hidden(text: str, hidden: str) -> None:
    kinds = ["email", "phone", "card", "iban"]
    assert Rules(Guardrails(enabled=True, redact_types=kinds)).apply(text, "question") == hidden
    assert Rules(Guardrails(enabled=True)).apply(text, "question") == text


@pytest.mark.parametrize(
    "text",
    [
        "From 2026-12-24 10:30 to 2026-12-31 11:45",
        "24/12/2026 and 31.12.2026, version 1.2.3.4",
        "20 days, 1,250,000 rows, 99.95 %, room 12-34",
        '{"rows":[{"id":12345,"value":17.25,"at":"2026-12-24T10:15:52.093994+00:00"}]}',
        "Order 4111111111111112",  # not a valid card number
        "In 2024-2026 and [S1] [S2]",
        "a@b and @name",
    ],
)
def test_ordinary_text_is_kept(text: str) -> None:
    kinds = ["email", "phone", "card", "iban"]
    assert Rules(Guardrails(enabled=True, redact_types=kinds)).apply(text, "question") == text


def test_topic_and_own_rule_refuse_with_the_chosen_message(corpus: Rag) -> None:
    rules = {
        "topic": {**ON, "prompt": "Leave and holidays"},
        "custom": {"salaries": {**ON, "prompt": "Never discuss salaries"}},
        "message": "Please ask HR.",
    }
    judge = Judge(topic="weather", salaries="salary")
    rag = make(corpus, judge, rules)
    assert rag.ask("annual leave", scope={"tenant": "A"}).status == "answered"
    # Question and answer, each in one call for the rules that look at it. Documents are not looked at.
    assert [stage for stage, _ in judge.judged()] == ["question", "answer"]
    system = next(system for alias, system, _ in judge.calls if alias == "judge")
    assert "Leave and holidays" in system and "Never discuss salaries" in system
    for question, guard in (("weather in Rome", "topic"), ("salary of Ana", "salaries")):
        with pytest.raises(GuardrailBlocked, match="^Please ask HR.$"):
            rag.ask(question, scope={"tenant": "A"})
        row = rag.audit(scope={"tenant": "A"}, limit=1)[0]
        assert row["status"] == "GuardrailBlocked" and guard in json.dumps(row["trace"])
    with pytest.raises(GuardrailBlocked, match="Please ask HR."):
        rag.retrieve("weather in Rome", scope={"tenant": "A"})


def test_an_answer_can_be_refused(corpus: Rag) -> None:
    rule = {**ON, "prompt": "No numbers", "applies_to": ["answer"]}
    judge = Judge(numbers="20 days")
    with pytest.raises(GuardrailBlocked):
        make(corpus, judge, {"custom": {"numbers": rule}}).ask("annual leave", scope={"tenant": "A"})
    assert [stage for stage, _ in judge.judged()] == ["answer"]


def test_rules_on_documents_share_a_call(corpus: Rag) -> None:
    everywhere = {**ON, "prompt": "p", "applies_to": ["documents"]}
    judge = Judge()
    rules = {
        "injection_detection": ON,
        "content_safety": ON,
        "custom": {"one": everywhere, "two": everywhere},
    }
    rag = make(corpus, judge, rules)
    hits = rag.retrieve("annual leave", scope={"tenant": "A"})
    assert len(judge.judged()) == 1 + len({hit.chunk.text for hit in hits})


def test_a_follow_up_is_judged_by_topic_once_it_is_complete(corpus: Rag) -> None:
    judge = Judge(topic="managers")
    rag = make(
        corpus,
        judge,
        {"topic": {**ON, "prompt": "Leave"}},
        sessions={"enabled": True, "rewrite_model": "primary", "scope_fields": ["tenant"]},
    )
    rag.ask("annual leave", scope={"tenant": "A"}, session_id="s")
    judge.calls.clear()
    rag.ask("and for managers?", scope={"tenant": "A"}, session_id="s")
    assert judge.judged()[0] == ("question", "Rewritten travel question")


@pytest.mark.parametrize(
    "answer", ['{"one":{"unsafe":false,"risk_score":0}}', '{"one":1,"two":2}', "[]", "no"]
)
def test_an_incomplete_decision_refuses(corpus: Rag, answer: str) -> None:
    judge = Judge()
    judge.call = lambda alias, messages, budget: CallResult(answer, alias)  # type: ignore[method-assign]
    rag = make(corpus, judge, {"custom": {name: {**ON, "prompt": "p"} for name in ("one", "two")}})
    with pytest.raises(GuardrailBlocked):
        rag.ask("annual leave", scope={"tenant": "A"})


def test_rules_can_be_tried_out(corpus: Rag) -> None:
    rules = {
        "custom": {"salaries": {**ON, "prompt": "p"}},
        "redact_types": ["email"],
        "blocked_patterns": ["xyz"],
    }
    rag = make(corpus, Judge(salaries="salary"), rules)
    tried = rag.try_guardrails("salary of a@b.org")
    assert tried == {
        "allowed": False,
        "text": "salary of [REDACTED]",
        "rules": [{"rule": "salaries", "blocked": True, "risk_score": 0.9}],
    }
    assert rag.try_guardrails("salary", "documents") == {"allowed": True, "text": "salary", "rules": []}
    assert not rag.try_guardrails("xyz")["allowed"]
    with pytest.raises(FeatureDisabled):
        corpus.try_guardrails("x")


@pytest.mark.parametrize(
    "wrong",
    [
        {"topic": {"enabled": True}},
        {"custom": {"a": {"enabled": True}}},
        {"custom": {"topic": {"enabled": False}}},
        {"custom": {"Not a name": {"enabled": False}}},
        {"custom": {"a": {"enabled": True, "prompt": "p", "applies_to": []}}},
        {"redact_types": ["name"]},
    ],
)
def test_mistakes_are_named(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Guardrails(enabled=True, **wrong)


def test_prompts_from_env(tmp_path: Path) -> None:
    from test_settings import FILLED, folder

    from configurable_rag import load_config
    from configurable_rag.errors import ConfigurationError

    values = {
        **FILLED,
        "RAG_GUARDRAILS_ENABLED": "true",
        "RAG_CONTEXT_FILES_ENABLED": "true",
        "RAG_INJECTION_CHECK_ENABLED": "true",
        "RAG_INJECTION_PROMPT": "Only this",
        "RAG_OWN_RULE_2_ENABLED": "true",
        "RAG_OWN_RULE_2_CHECKS": "Documents, answer",
        "RAG_HIDE_PERSONAL_DATA": "email,phone",
        "RAG_CHECK_MODEL": "openai/c",
    }
    cfg = load_config(folder(tmp_path / "a", **values)).guardrails
    assert cfg.injection_detection.prompt == "Only this" and set(cfg.semantic()) == {"injection", "rule_2"}
    rule = cfg.custom["rule_2"]
    assert rule.prompt == FILLED["RAG_OWN_RULE_2_PROMPT"] and rule.applies_to == ["documents", "answer"]
    assert rule.model == "check" and cfg.redact_types == ["email", "phone"]
    with pytest.raises(ConfigurationError, match="may contain only: email, phone, card, iban"):
        load_config(folder(tmp_path / "b", **{**values, "RAG_HIDE_PERSONAL_DATA": "names"}))


STAGE_RULES = {
    "blocked_patterns": ["forbidden"],
    "redact_types": ["email"],
    "content_safety": ON,
    "custom": {"names": {**ON, "prompt": "No names", "applies_to": ["question", "documents", "answer"]}},
}


@pytest.mark.parametrize(
    "stages",
    [["question"], ["documents"], ["answer"], ["question", "answer"], ["question", "documents", "answer"]],
)
def test_guardrails_run_only_at_the_chosen_stages(corpus: Rag, stages: list[str]) -> None:
    judge = Judge(content="\0")
    rag = make(corpus, judge, {**STAGE_RULES, "stages": stages})
    assert rag.ask("annual leave for a@example.com", scope={"tenant": "A"}).status == "answered"
    assert {stage for stage, _ in judge.judged()} == set(stages)
    written = next(user for alias, _, user in judge.calls if alias == "primary")
    assert ("[REDACTED]" in written) == ("question" in stages)
    if "question" in stages:
        with pytest.raises(GuardrailBlocked):
            rag.ask("forbidden leave", scope={"tenant": "A"})
    else:
        rag.ask("forbidden leave", scope={"tenant": "A"})
    for place in ("question", "documents", "answer"):
        assert rag.try_guardrails("forbidden", place)["allowed"] == (place not in stages)


def test_each_rule_has_its_own_places(corpus: Rag) -> None:
    rules = {
        "patterns_apply_to": ["answer"],
        "blocked_patterns": ["leave"],
        "redact_types": ["email"],
        "redact_types_apply_to": ["question"],
    }
    rag = make(corpus, Judge(), rules)
    with pytest.raises(GuardrailBlocked):  # the question passes, the answer does not
        rag.ask("annual leave", scope={"tenant": "A"})
    assert rag.audit(scope={"tenant": "A"}, limit=1)[0]["model_calls"] == 1
    assert rag.try_guardrails("a@example.com", "question")["text"] == "[REDACTED]"
    assert rag.try_guardrails("a@example.com", "documents")["text"] == "a@example.com"


@pytest.mark.parametrize(
    "rules",
    [
        {"stages": ["answer"], "topic": {**ON, "prompt": "x"}},
        {"stages": ["answer"], "injection_detection": ON},
        {"stages": ["question"], "blocked_patterns": ["x"], "patterns_apply_to": ["answer"]},
        {"stages": ["question"], "redact_types": ["email"], "redact_types_apply_to": ["answer"]},
        {"stages": []},
    ],
)
def test_a_rule_that_would_never_run_is_refused(rules: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Guardrails.model_validate({"enabled": True, **rules})
