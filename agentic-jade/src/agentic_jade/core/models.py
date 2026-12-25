"""Plain data passed between the optimizer, the advisors and the run history."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

import numpy as np
from numpy.typing import NDArray

from agentic_jade.common.errors import InvalidProblem

Array = NDArray[np.float64]
BatchObjective = Callable[[Array], Array]
"""Takes an (n, dim) array of candidates and returns n values to minimize."""


def check_day(day: str) -> str:
    try:
        return date.fromisoformat(day).isoformat()
    except ValueError as error:
        raise InvalidProblem(f"{day!r} is not a day; write it as YYYY-MM-DD") from error


@dataclass(frozen=True)
class Problem:
    """What is being minimized.

    `name` identifies the objective, `family` groups variants of it, and `day` (YYYY-MM-DD) is the day the
    simulation stands for. Values are only comparable between runs of the same name and day.
    Inside the core every objective is minimized; `maximize` records that the values were negated.
    """

    name: str
    lower: Array
    upper: Array
    family: str = ""
    description: str = ""
    day: str = ""
    maximize: bool = False
    current: Array = field(default_factory=lambda: np.empty(0))
    """What the plant runs with now, one row per operating point. These points always enter generation 0."""

    def __post_init__(self) -> None:
        lower = np.atleast_1d(np.asarray(self.lower, dtype=float))
        upper = np.atleast_1d(np.asarray(self.upper, dtype=float))
        if not self.name.strip():
            raise InvalidProblem("the problem needs a name, because history is looked up by it")
        if lower.ndim != 1 or lower.shape != upper.shape:
            raise InvalidProblem("lower and upper bounds must be lists of the same length")
        if not (np.isfinite(lower).all() and np.isfinite(upper).all() and (lower < upper).all()):
            raise InvalidProblem("every lower bound must be finite and below its upper bound")
        if self.day:
            object.__setattr__(self, "day", check_day(self.day))
        object.__setattr__(self, "lower", lower)
        object.__setattr__(self, "upper", upper)
        current = np.asarray(self.current, dtype=float)
        current = np.atleast_2d(current) if current.size else np.empty((0, len(lower)))
        if current.ndim != 2 or current.shape[1] != len(lower):
            raise InvalidProblem(f"the current settings need {len(lower)} values each")
        outside = sorted({int(i) + 1 for i in np.nonzero(~((current >= lower) & (current <= upper)))[1]})
        if outside:
            raise InvalidProblem(f"the current settings are outside the bounds for variable {outside}")
        object.__setattr__(self, "current", current)

    @property
    def dim(self) -> int:
        return len(self.lower)


@dataclass(frozen=True)
class StopRule:
    """A run ends at whichever comes first (BR-STOP-001..003). None switches a rule off."""

    budget: int
    """Simulations allowed."""
    improvement: float | None = None
    """Share by which the best value must beat the best of the initial population: 0.05 is 5%.
    Only applies when that population contains points of previous runs."""
    target: float | None = None


@dataclass(frozen=True)
class HyperParams:
    """JADE settings. mu_cr and mu_f are starting values: JADE adapts them every generation."""

    pop_size: int
    p: float = 0.05
    c: float = 0.1
    mu_cr: float = 0.5
    mu_f: float = 0.5
    use_archive: bool = True


@dataclass(frozen=True)
class StartPlan:
    params: HyperParams
    seed_fraction: float
    reason: str


@dataclass(frozen=True)
class ReviewPlan:
    """A mid-run change. None keeps the current value; restart_fraction 0 means no restart."""

    reason: str
    p: float | None = None
    c: float | None = None
    mu_cr: float | None = None
    mu_f: float | None = None
    restart_fraction: float = 0.0


@dataclass(frozen=True)
class Snapshot:
    """State of the search at a review point. The segment is the part since the previous review."""

    evals: int
    budget: int
    generation: int
    best: float
    median: float
    diversity: float
    mu_cr: float
    mu_f: float
    p: float
    c: float
    segment_start_best: float
    segment_success_rate: float
    generations_without_improvement: int
    failed_evals: int = 0
    initial_best: float = math.inf


@dataclass(frozen=True)
class Decision:
    """One advisor decision as it was applied, kept for the audit trail."""

    stage: str
    evals: int
    source: str
    reason: str
    applied: dict[str, float | int | bool]
    limited: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Point:
    x: list[float]
    fitness: float


@dataclass(frozen=True)
class RunRecord:
    """What one run leaves behind for later runs."""

    problem: str
    family: str
    lower: list[float]
    upper: list[float]
    budget: int
    evals: int
    seed: int | None
    status: str
    best_fitness: float
    params: HyperParams | None
    learned_mu_cr: float
    learned_mu_f: float
    warm_started: int
    population: list[Point]
    """The final population, best first."""
    decisions: list[Decision]
    day: str = ""
    progress: list[tuple[int, float]] = field(default_factory=list)
    """A few (evaluations used, best value so far) pairs, first to last."""
    failed_evals: int = 0
    initial_best: float = math.nan
    stop_reason: str = ""
    maximize: bool = False
    created_at: str = ""
    run_id: int | None = None

    @property
    def dim(self) -> int:
        return len(self.lower)
