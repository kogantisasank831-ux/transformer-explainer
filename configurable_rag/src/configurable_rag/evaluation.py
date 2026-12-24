"""Offline datasets; optional Ragas metrics use the same bounded LiteLLM gateway."""

from __future__ import annotations

import asyncio
import math
import os
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import Field

from .adapters.common import optional
from .batch import read_jsonl
from .config import Strict
from .errors import ConfigurationError, FeatureDisabled, IntegrationError
from .models import Budget
from .output import CITATION

if TYPE_CHECKING:
    from .pipeline import Rag


class EvaluationCase(Strict):
    question: str = Field(min_length=1)
    reference: str | None = None
    expected_sources: list[str] = Field(default_factory=list)
    expected_status: str | None = None


def normalize(text: str) -> str:
    return " ".join(CITATION.sub("", text).casefold().split())


def ragas_scores(
    rag: Rag, case: EvaluationCase, contexts: list[str], answer: str, metrics: list[str], budget: Budget
) -> dict[str, float]:
    os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
    optional("ragas", "evaluation")
    from langchain_core.outputs import Generation, LLMResult
    from ragas.dataset_schema import SingleTurnSample
    from ragas.llms import BaseRagasLLM
    from ragas.metrics import Faithfulness, LLMContextPrecisionWithReference, LLMContextRecall
    from ragas.run_config import RunConfig

    class GatewayLLM(BaseRagasLLM):
        def generate_text(
            self, prompt: Any, n: int = 1, temperature: float = 0.01, stop: Any = None, callbacks: Any = None
        ) -> LLMResult:
            generations = []
            for _ in range(n):
                result = rag.gateway.call(
                    rag.config.evaluation.model, [{"role": "user", "content": prompt.to_string()}], budget
                )
                generations.append(Generation(text=result.text))
            return LLMResult(generations=[generations])

        async def agenerate_text(
            self, prompt: Any, n: int = 1, temperature: float = 0.01, stop: Any = None, callbacks: Any = None
        ) -> LLMResult:
            return self.generate_text(prompt, n, temperature, stop, callbacks)

        async def generate(
            self, prompt: Any, n: int = 1, temperature: float = 0.01, stop: Any = None, callbacks: Any = None
        ) -> LLMResult:
            # Application retry policy is authoritative; no Ragas transport retries.
            return await self.agenerate_text(prompt, n, temperature, stop, callbacks)

        def is_finished(self, response: LLMResult) -> bool:
            return True

    bridge = GatewayLLM()
    classes = {
        "faithfulness": Faithfulness,
        "context_precision": LLMContextPrecisionWithReference,
        "context_recall": LLMContextRecall,
    }
    sample = SingleTurnSample(
        user_input=case.question, reference=case.reference, response=answer, retrieved_contexts=contexts
    )

    async def run() -> dict[str, float]:
        results = {}
        for name in metrics:
            if name not in classes:
                continue
            metric = classes[name](llm=bridge)
            metric.init(RunConfig(max_retries=0, max_workers=1, timeout=budget.remaining()))
            value = float(await metric.single_turn_ascore(sample, timeout=budget.remaining()))
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise IntegrationError(f"Ragas metric {name} returned an invalid score")
            results[name] = value
        return results

    return asyncio.run(run())


def evaluate_dataset(rag: Rag, path: Path, scope: dict[str, Any]) -> dict[str, Any]:
    cfg = rag.config.evaluation
    if not cfg.enabled:
        raise FeatureDisabled("Evaluation is disabled")
    cases = [
        EvaluationCase.model_validate(value) for value in read_jsonl(path, 10 * 1024 * 1024, cfg.max_cases)
    ]
    context_metrics = bool({"context_precision", "context_recall"} & set(cfg.metrics))
    answer_metrics = bool({"faithfulness", "answer_exact_match"} & set(cfg.metrics))
    for case in cases:
        if case.expected_status is not None and not answer_metrics:
            raise ConfigurationError("expected_status requires answer evaluation")
        if case.expected_status not in (None, "answered"):
            continue
        if cfg.engine == "builtin" and context_metrics and not case.expected_sources:
            raise ConfigurationError("Builtin context metrics need expected_sources in every case")
        if (
            "answer_exact_match" in cfg.metrics or (cfg.engine == "ragas" and context_metrics)
        ) and not case.reference:
            raise ConfigurationError("Selected metrics need reference text in every case")
    rows = []
    for i, case in enumerate(cases):
        started = time.monotonic()
        answer = rag.ask(case.question, scope=scope) if answer_metrics else None
        details = {"status_match": answer.status == case.expected_status} if case.expected_status else {}
        if answer is not None and answer.status != "answered":
            rows.append(
                {
                    "case": i + 1,
                    "status": answer.status,
                    "scores": {},
                    "latency_seconds": time.monotonic() - started,
                    **details,
                }
            )
            continue
        if case.expected_status not in (None, "answered"):
            rows.append(
                {
                    "case": i + 1,
                    "status": answer.status,
                    "scores": {},
                    "latency_seconds": time.monotonic() - started,
                    **details,
                }
            )
            continue
        if answer is not None:
            contexts = [source["text"] for source in answer.sources if source.get("kind") == "document"]
            sources = {source["source"] for source in answer.sources if source.get("kind") == "document"}
        else:
            hits = rag.retrieve(case.question, scope=scope)
            contexts = [hit.chunk.text for hit in hits]
            sources = {hit.chunk.source for hit in hits}
        scores: dict[str, float] = {}
        if cfg.engine == "builtin":
            expected = set(case.expected_sources)
            relevant = len(sources & expected)
            if "context_precision" in cfg.metrics:
                scores["context_precision"] = relevant / len(sources) if sources else 0.0
            if "context_recall" in cfg.metrics:
                scores["context_recall"] = relevant / len(expected)
            if "faithfulness" in cfg.metrics:
                if answer.assessment is None or answer.assessment.support is None:
                    raise IntegrationError("Faithfulness needs a completed claim-support assessment")
                scores["faithfulness"] = answer.assessment.support
        else:
            budget = Budget.from_config(rag.config)
            scores.update(
                ragas_scores(rag, case, contexts, answer.answer if answer else "", cfg.metrics, budget)
            )
        if "answer_exact_match" in cfg.metrics:
            scores["answer_exact_match"] = float(normalize(answer.answer) == normalize(case.reference))
        rows.append(
            {
                "case": i + 1,
                "status": "ok",
                "scores": scores,
                "latency_seconds": time.monotonic() - started,
                **details,
            }
        )
    means = {
        name: sum(values) / len(values)
        for name in cfg.metrics
        if (values := [row["scores"][name] for row in rows if name in row["scores"]])
    }
    unanswered_rate = sum(r["status"] not in ("ok", "answered") for r in rows) / max(len(rows), 1)
    failures = [name for name, minimum in cfg.minimum_scores.items() if means.get(name, -1) < minimum]
    if cfg.max_unanswered_rate is not None and unanswered_rate > cfg.max_unanswered_rate:
        failures.append("max_unanswered_rate")
    if any(row.get("status_match") is False for row in rows):
        failures.append("expected_status")
    if not rows:
        failures.append("empty_dataset")
    return {
        "engine": cfg.engine,
        "cases": len(rows),
        "scored_cases": sum(r["status"] == "ok" for r in rows),
        "means": means,
        "results": rows,
        "unanswered_rate": unanswered_rate if answer_metrics else None,
        "passed": not failures,
        "failed_gates": failures,
        "note": "Scores are dataset diagnostics, not calibrated probabilities. Unanswered cases are reported separately.",
    }
