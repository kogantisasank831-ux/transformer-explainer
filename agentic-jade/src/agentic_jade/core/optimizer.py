"""The agent loop: plan, search, review, search again, remember."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Protocol

import numpy as np

from agentic_jade.common.errors import InvalidProblem
from agentic_jade.core.advisors import Advisor
from agentic_jade.core.jade import Jade
from agentic_jade.core.limits import MIN_BUDGET, limit_review, limit_start
from agentic_jade.core.models import (
    Array,
    BatchObjective,
    Decision,
    HyperParams,
    Problem,
    RunRecord,
    Snapshot,
    StopRule,
)
from agentic_jade.core.warm_start import initial_population, points_of, relevant_runs

PROGRESS_POINTS = 8


class RunHistory(Protocol):
    def runs(self, problem: Problem) -> list[RunRecord]: ...

    def save(self, record: RunRecord) -> int: ...


@dataclass(frozen=True)
class RunResult:
    x: Array
    fitness: float
    population: Array
    """The final population, one row per point, best first."""
    population_values: Array
    initial_fitness: float
    """The best value of the initial population, which the improvement is measured against."""
    current_fitness: float | None
    """The best simulated value of the plant's current settings, if they were given and could be simulated."""
    stop_reason: str
    evals: int
    generations: int
    params: HyperParams
    warm_started: int
    decisions: list[Decision]
    trace: list[tuple[int, float]]
    """(evaluations used, best value so far) after every generation."""


def optimize(problem: Problem, evaluate: BatchObjective, *, stop: StopRule, advisor: Advisor,
             history: RunHistory | None = None, previous: list[RunRecord] | None = None, seed: int | None = None, reviews: int = 4,
             on_decision: Callable[[Decision], None] | None = None) -> RunResult:
    """Minimize `evaluate` until a stop rule holds, with `reviews` advisor reviews along the way.

    `previous` names the only earlier runs to use. Without it, they are looked up in the history.
    """
    budget = stop.budget
    if budget < MIN_BUDGET:
        raise InvalidProblem(f"the budget must be at least {MIN_BUDGET} evaluations")
    if stop.improvement is not None and not stop.improvement > 0:
        raise InvalidProblem("the improvement to stop at must be above 0, such as 0.05 for 5%")
    if reviews < 0:
        raise InvalidProblem("the number of reviews cannot be negative")

    rng = np.random.default_rng(seed)
    decisions: list[Decision] = []

    def record(decision: Decision) -> None:
        decisions.append(decision)
        if on_decision:
            on_decision(decision)

    if previous is None:
        previous = history.runs(problem) if history else []
    runs = relevant_runs(problem, previous)
    plan, limited = limit_start(advisor.plan_start(problem, stop, runs), problem.dim, budget)
    params = plan.params
    population, warm, reused = initial_population(problem, runs, params.pop_size, plan.seed_fraction, rng)
    if not reused:  # BR-STOP-004: a run without points of previous runs is not cut short
        stop = replace(stop, improvement=None)
    record(Decision("start", 0, advisor.source, plan.reason, {
        "pop_size": params.pop_size, "p": params.p, "c": params.c, "mu_cr": params.mu_cr, "mu_f": params.mu_f,
        "use_archive": params.use_archive, "seed_fraction": plan.seed_fraction, "seeded_points": warm,
    }, limited))

    jade = Jade(problem, params, evaluate, rng)
    status = "interrupted"
    trace: list[tuple[int, float]] = []
    current: float | None = None
    try:
        jade.initialize(population)
        now = jade.fitness[: min(len(problem.current), params.pop_size // 2)]
        current = float(now.min()) if len(now) and np.isfinite(now).any() else None
        trace.append((jade.evals, jade.best))
        for part in range(1, reviews + 2):
            segment = _Segment(jade)
            _search(jade, budget * part // (reviews + 1), stop, trace)
            if _stop_reason(jade, stop):
                break
            record(_review(problem, jade, advisor, budget, decisions, segment))
            trace.append((jade.evals, jade.best))
        status = "finished"
    finally:
        # BR-HIST-002: evaluations can be expensive, so a run that breaks off is remembered as well.
        if history and len(jade.x) and np.isfinite(jade.best):
            history.save(_to_record(problem, jade, params, budget, seed, status, warm, decisions, trace,
                                    _stop_reason(jade, stop)))
    order = np.argsort(jade.fitness, kind="stable")
    return RunResult(jade.best_x, jade.best, jade.x[order], jade.fitness[order], jade.initial_best, current,
                     _stop_reason(jade, stop), jade.evals, jade.generation, params, warm, decisions, trace)


class _Segment:
    """Where the counters stood when a part of the run began."""

    def __init__(self, jade: Jade) -> None:
        self.best, self.trials, self.successes = jade.best, jade.trials, jade.successes


def _stop_reason(jade: Jade, stop: StopRule) -> str:
    """Why the run should end now, or nothing."""
    if stop.target is not None and jade.best <= stop.target:
        return "target"
    if stop.improvement is not None and jade.improvement >= stop.improvement:
        return "improvement"
    return "budget" if jade.evals >= stop.budget else ""


def _search(jade: Jade, until: int, stop: StopRule, trace: list[tuple[int, float]]) -> None:
    while jade.evals < until and not _stop_reason(jade, stop):
        jade.step(until - jade.evals)
        trace.append((jade.evals, jade.best))


def _review(problem: Problem, jade: Jade, advisor: Advisor, budget: int, decisions: list[Decision],
            segment: _Segment) -> Decision:
    snapshot = Snapshot(
        evals=jade.evals, budget=budget, generation=jade.generation, best=jade.best,
        median=float(np.median(jade.fitness)), diversity=jade.diversity, mu_cr=jade.mu_cr, mu_f=jade.mu_f,
        p=jade.p, c=jade.c, segment_start_best=segment.best,
        segment_success_rate=(jade.successes - segment.successes) / max(1, jade.trials - segment.trials),
        generations_without_improvement=jade.generation - jade.last_improvement,
        failed_evals=jade.failed_evals, initial_best=jade.initial_best,
    )
    plan, limited = limit_review(advisor.review(problem, snapshot, list(decisions)))
    changes: dict[str, float | int | bool] = {}
    for name in ("p", "c", "mu_cr", "mu_f"):
        value = getattr(plan, name)
        if value is not None:
            setattr(jade, name, value)
            changes[name] = value
    if plan.restart_fraction > 0:
        changes["restarted_points"] = jade.restart_worst(plan.restart_fraction, budget - jade.evals)
    return Decision("review", snapshot.evals, advisor.source, plan.reason, changes, limited)


def _to_record(problem: Problem, jade: Jade, params: HyperParams, budget: int, seed: int | None, status: str,
               warm: int, decisions: list[Decision], trace: list[tuple[int, float]],
               stop_reason: str) -> RunRecord:
    learned = np.mean(jade.mu_history, axis=0) if jade.mu_history else (params.mu_cr, params.mu_f)
    return RunRecord(
        problem=problem.name, family=problem.family, lower=problem.lower.tolist(), upper=problem.upper.tolist(),
        budget=budget, evals=jade.evals, seed=seed, status=status, best_fitness=jade.best, params=params,
        learned_mu_cr=float(learned[0]), learned_mu_f=float(learned[1]), warm_started=warm,
        population=points_of(jade.x, jade.fitness), decisions=decisions, day=problem.day,
        progress=_thin(trace, PROGRESS_POINTS), failed_evals=jade.failed_evals,
        initial_best=jade.initial_best, stop_reason=stop_reason, maximize=problem.maximize,
    )


def _thin(trace: list[tuple[int, float]], count: int) -> list[tuple[int, float]]:
    """Evenly spread entries of the trace that have a finite value, including the first and the last."""
    finite = [entry for entry in trace if np.isfinite(entry[1])]
    if len(finite) <= count:
        return finite
    return [finite[int(i)] for i in np.linspace(0, len(finite) - 1, count)]
