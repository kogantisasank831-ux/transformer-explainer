"""The Python API: `optimize` wires an objective, an advisor and the run history together."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, replace
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np

from agentic_jade.adapters.evaluation import population_objective
from agentic_jade.adapters.llm_advisor import Ask, LLMAdvisor
from agentic_jade.adapters.sqlite_history import SqliteHistory
from agentic_jade.common.errors import AdvisorError, InvalidProblem
from agentic_jade.core import optimizer
from agentic_jade.core.advisors import Advisor, FallbackAdvisor, PlainAdvisor, RuleAdvisor
from agentic_jade.core.models import BatchObjective, Decision, Problem, RunRecord, StopRule, check_day
from agentic_jade.core.optimizer import RunResult
from agentic_jade.core.warm_start import provided_population

DEFAULT_HISTORY = "jade_history.db"
DEFAULT_BUDGET = 5000
DEFAULT_IMPROVEMENT = 0.05


@dataclass(frozen=True)
class Population:
    """A previous population from outside the history: one row per point, optionally with its values and day."""

    x: Any
    values: Any = None
    day: str | date = ""


Previous = str | date | int | Population


def make_advisor(name: str | Ask, model: str | None = None, base_url: str | None = None) -> Advisor:
    """'claude', 'llm' for any other model, 'rules', 'plain' for the paper's fixed settings, or your own function.

    'llm' needs a model name, and a base_url unless it is a model of OpenAI. A function gets the system prompt and
    the message and returns the model's text. When a model fails, the rules take over.
    """
    if not isinstance(name, str):
        return FallbackAdvisor(LLMAdvisor(name, model or "llm"), RuleAdvisor())
    if name != "llm" and base_url:
        raise InvalidProblem("a base_url needs advisor='llm'")
    if name == "plain":
        return PlainAdvisor()
    if name == "rules":
        return RuleAdvisor()
    primary: Advisor
    try:
        if name == "claude":
            from agentic_jade.adapters.claude_advisor import DEFAULT_MODEL, ClaudeAdvisor

            primary = ClaudeAdvisor(model or DEFAULT_MODEL)
        elif name == "llm":
            if not model:
                raise InvalidProblem("the llm advisor needs a model name")
            from agentic_jade.adapters.openai_advisor import OpenAICompatibleAdvisor

            primary = OpenAICompatibleAdvisor(model, base_url)
        else:
            raise InvalidProblem(f"unknown advisor {name!r}: use claude, llm, rules or plain")
    except ImportError as error:
        raise InvalidProblem(f"the {name} advisor needs: pip install 'agentic-jade[{name}]'") from error
    except AdvisorError as error:
        primary = _Unavailable(error, model or name)
    return FallbackAdvisor(primary, RuleAdvisor())


class _Unavailable:
    """Stands in for an advisor that could not be set up, so that the reason shows up in the decisions."""

    def __init__(self, error: AdvisorError, source: str) -> None:
        self._error, self.source = error, source

    def plan_start(self, *_: Any) -> Any:
        raise self._error

    def review(self, *_: Any) -> Any:
        raise self._error


def optimize(objective: Callable[..., Any], lower: Sequence[float], upper: Sequence[float], *, name: str,
             maximize: bool = False,
             improvement: float | None = DEFAULT_IMPROVEMENT, budget: int = DEFAULT_BUDGET, target: float | None = None,
             family: str = "", description: str = "", advisor: str | Ask | Advisor = "claude",
             model: str | None = None, base_url: str | None = None, day: str | date | None = None,
             previous: Previous | Sequence[Previous] | None = None, current: Any = None, history: str | Path | None = DEFAULT_HISTORY, seed: int | None = None,
             reviews: int = 4, vectorized: bool = False,
             workers: int = 1, pass_day: bool = False,
             on_decision: Callable[[Decision], None] | None = None) -> RunResult:
    """Minimize `objective` within the bounds, or maximize it with `maximize=True`.

    The run stops once the best value beats the best of the initial population by `improvement` (0.05 is 5%),
    if that population contains points of previous runs; a first run goes on. It also stops
    once `budget` simulations are used, or once `target` is reached, whichever comes first. `None` switches
    off `improvement` or `target`.

    `name` is how later runs find this one, so use the same name for the same objective and a new name when
    the objective changes. Give variants a common `family` to let them learn from each other.
    `day` is the day the simulation stands for (default: today). `previous` says which earlier populations to
    use, and then only those are used: "same-day", a day such as "2026-12-23", the number of a stored run, a
    `Population`, or a list of these. Without it, all stored runs of the problem count, this day's first.
    `current` is what the plant runs with now: one setting per variable, or a list of such points. They always
    enter generation 0, before points of previous runs, and the result says what they are worth in the simulation.
    `advisor` decides the hyperparameters: "claude"; "llm" with a `model` and, for anything but OpenAI, the
    `base_url` of an OpenAI-compatible API; "rules"; "plain"; or a function from system prompt and message to text.
    `history=None` runs without memory. `vectorized=True` passes the whole population, one row each.
    `workers` simulations run at the same time, each in its own process. `pass_day=True` calls the objective
    with the keyword argument `day`. An objective raises `SimulationFailed` for a candidate it cannot compute.
    """
    problem = Problem(name, np.asarray(lower, float), np.asarray(upper, float), family, description,
                      str(day or date.today()), maximize, np.empty(0) if current is None else np.asarray(current, float))
    store = SqliteHistory(history) if history is not None else None
    if vectorized and workers != 1:
        raise InvalidProblem("a vectorized objective gets the whole population at once, so it cannot use workers")
    runs = None if previous is None else select_runs(problem, store, previous)
    if pass_day:
        objective = partial(objective, day=problem.day)
    sign = -1.0 if maximize else 1.0
    context: AbstractContextManager[BatchObjective]
    if vectorized:
        context = nullcontext(lambda x: sign * np.asarray(objective(x), dtype=float))
    else:
        context = population_objective(objective, workers, maximize=maximize)
    chosen = (make_advisor(advisor, model, base_url) if isinstance(advisor, str) or callable(advisor)
              else advisor)
    with context as evaluate:
        result = optimizer.optimize(
            problem, evaluate,
            stop=StopRule(budget, improvement, None if target is None else sign * target),
            advisor=chosen,
            history=store, previous=runs, seed=seed, reviews=reviews, on_decision=on_decision,
        )
    if not maximize:
        return result
    return replace(result, fitness=-result.fitness, initial_fitness=-result.initial_fitness,
                   current_fitness=None if result.current_fitness is None else -result.current_fitness,
                   population_values=-result.population_values, trace=[(n, -best) for n, best in result.trace])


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
            if run.maximize != problem.maximize:
                raise InvalidProblem(f"run {choice} was optimized in the other direction")
            found = [run]
        elif choice == "same-day":  # the first run of a day has nothing to start from, which is fine
            found = store.runs_of_day(problem, problem.day)
        else:
            day = check_day(str(choice))
            found = store.runs_of_day(problem, day)
            if not any(run.maximize == problem.maximize for run in found):
                raise InvalidProblem(f"there is no stored run of {problem.name} for {day}")
        found = [run for run in found if run.maximize == problem.maximize]
        runs |= {run.run_id: run for run in found}
    return list(runs.values())
