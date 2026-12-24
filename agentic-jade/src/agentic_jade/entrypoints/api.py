"""The Python API: `minimize` wires an objective, an advisor and the run history together."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from agentic_jade.adapters.evaluation import population_objective
from agentic_jade.adapters.sqlite_history import SqliteHistory
from agentic_jade.common.errors import AdvisorError, InvalidProblem
from agentic_jade.core.advisors import Advisor, FallbackAdvisor, PlainAdvisor, RuleAdvisor
from agentic_jade.core.models import Decision, Problem, RunRecord, check_day
from agentic_jade.core.optimizer import RunResult, optimize
from agentic_jade.core.warm_start import provided_population

DEFAULT_HISTORY = "jade_history.db"


@dataclass(frozen=True)
class Population:
    """A previous population from outside the history: one row per point, optionally with its values and day."""

    x: Any
    values: Any = None
    day: str | date = ""


Previous = str | date | int | Population


def make_advisor(name: str, model: str | None = None) -> Advisor:
    """'claude' (falls back to the rules), 'rules', or 'plain' for the paper's fixed settings."""
    if name == "plain":
        return PlainAdvisor()
    if name == "rules":
        return RuleAdvisor()
    if name != "claude":
        raise InvalidProblem(f"unknown advisor {name!r}: use claude, rules or plain")
    try:
        from agentic_jade.adapters.claude_advisor import DEFAULT_MODEL, ClaudeAdvisor
    except ImportError as error:
        raise InvalidProblem("the claude advisor needs: pip install 'agentic-jade[claude]'") from error
    try:
        return FallbackAdvisor(ClaudeAdvisor(model or DEFAULT_MODEL), RuleAdvisor())
    except AdvisorError as error:
        return FallbackAdvisor(_Unavailable(error), RuleAdvisor())


class _Unavailable:
    """Stands in for an advisor that could not be set up, so that the reason shows up in the decisions."""

    source = "claude"

    def __init__(self, error: AdvisorError) -> None:
        self._error = error

    def plan_start(self, *_: Any) -> Any:
        raise self._error

    def review(self, *_: Any) -> Any:
        raise self._error


def minimize(objective: Callable[..., Any], lower: Sequence[float], upper: Sequence[float], *, name: str,
             budget: int, family: str = "", description: str = "", advisor: str | Advisor = "claude",
             model: str | None = None, day: str | date | None = None,
             previous: Previous | Sequence[Previous] | None = None, history: str | Path | None = DEFAULT_HISTORY, seed: int | None = None,
             reviews: int = 4, target: float | None = None, vectorized: bool = False,
             workers: int = 1, pass_day: bool = False,
             on_decision: Callable[[Decision], None] | None = None) -> RunResult:
    """Minimize `objective` within the bounds.

    `name` is how later runs find this one, so use the same name for the same objective and a new name when
    the objective changes. Give variants a common `family` to let them learn from each other.
    `day` is the day the simulation stands for (default: today). `previous` says which earlier populations to
    use, and then only those are used: "same-day", a day such as "2026-12-23", the number of a stored run, a
    `Population`, or a list of these. Without it, all stored runs of the problem count, this day's first.
    `history=None` runs without memory. `vectorized=True` passes the whole population, one row each.
    `workers` simulations run at the same time, each in its own process. `pass_day=True` calls the objective
    with the keyword argument `day`. An objective raises `SimulationFailed` for a candidate it cannot compute.
    """
    problem = Problem(name, np.asarray(lower, float), np.asarray(upper, float), family, description,
                      str(day or date.today()))
    store = SqliteHistory(history) if history is not None else None
    if vectorized and workers != 1:
        raise InvalidProblem("a vectorized objective gets the whole population at once, so it cannot use workers")
    runs = None if previous is None else select_runs(problem, store, previous)
    if pass_day:
        objective = partial(objective, day=problem.day)
    with nullcontext(objective) if vectorized else population_objective(objective, workers) as evaluate:
        return optimize(
            problem, evaluate, budget=budget,
            advisor=make_advisor(advisor, model) if isinstance(advisor, str) else advisor,
            history=store, previous=runs, seed=seed, reviews=reviews, target=target, on_decision=on_decision,
        )


def select_runs(problem: Problem, store: SqliteHistory | None,
                previous: Previous | Sequence[Previous]) -> list[RunRecord]:
    """The runs that the caller asked for (BR-WARM-005). Asking for something that is not there is an error."""
    choices = [previous] if isinstance(previous, (str, date, int, Population)) else list(previous)
    runs: dict[object, RunRecord] = {}
    for choice in choices:
        if isinstance(choice, Population):
            runs[id(choice)] = provided_population(problem, choice.x, choice.values, str(choice.day))
            continue
        if store is None:
            raise InvalidProblem("previous days and runs need a history file")
        if isinstance(choice, int):
            run = store.run(choice)
            if run is None:
                raise InvalidProblem(f"there is no stored run {choice}")
            if run.dim != problem.dim or (run.problem != problem.name
                                          and not (problem.family and run.family == problem.family)):
                raise InvalidProblem(f"run {choice} belongs to {run.problem} with {run.dim} variables; "
                                     "give both problems the same family to reuse it")
            found = [run]
        elif choice == "same-day":  # the first run of a day has nothing to start from, which is fine
            found = store.runs_of_day(problem, problem.day)
        else:
            day = check_day(str(choice))
            found = store.runs_of_day(problem, day)
            if not found:
                raise InvalidProblem(f"there is no stored run of {problem.name} for {day}")
        runs |= {run.run_id: run for run in found}
    return list(runs.values())
