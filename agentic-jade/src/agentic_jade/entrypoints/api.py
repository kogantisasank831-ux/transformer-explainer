"""The Python API: `minimize` wires an objective, an advisor and the run history together."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from agentic_jade.adapters.sqlite_history import SqliteHistory
from agentic_jade.common.errors import AdvisorError, InvalidProblem
from agentic_jade.core.advisors import Advisor, FallbackAdvisor, PlainAdvisor, RuleAdvisor
from agentic_jade.core.models import Array, BatchObjective, Decision, Problem
from agentic_jade.core.optimizer import RunResult, optimize

DEFAULT_HISTORY = "jade_history.db"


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


def one_by_one(objective: Callable[[Array], float]) -> BatchObjective:
    """Turn an objective for a single candidate into one for a whole population."""
    return lambda population: np.array([float(objective(x)) for x in population])


def minimize(objective: Callable[[Array], Any], lower: Sequence[float], upper: Sequence[float], *, name: str,
             budget: int, family: str = "", description: str = "", advisor: str | Advisor = "claude",
             model: str | None = None, history: str | Path | None = DEFAULT_HISTORY, seed: int | None = None,
             reviews: int = 4, target: float | None = None, vectorized: bool = False,
             on_decision: Callable[[Decision], None] | None = None) -> RunResult:
    """Minimize `objective` within the bounds.

    `name` is how later runs find this one, so use the same name for the same objective and a new name when
    the objective changes. Give variants a common `family` to let them learn from each other.
    `history=None` runs without memory. `vectorized=True` passes the whole population, one row each.
    """
    return optimize(
        Problem(name, np.asarray(lower, float), np.asarray(upper, float), family, description),
        objective if vectorized else one_by_one(objective),
        budget=budget,
        advisor=make_advisor(advisor, model) if isinstance(advisor, str) else advisor,
        history=SqliteHistory(history) if history is not None else None,
        seed=seed, reviews=reviews, target=target, on_decision=on_decision,
    )
