"""Compare advisors on shifted test functions with equal evaluation budgets."""

from __future__ import annotations

import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np

from agentic_jade.adapters.sqlite_history import SqliteHistory
from agentic_jade.core.functions import FUNCTIONS, shifted
from agentic_jade.core.models import Problem, StopRule
from agentic_jade.core.optimizer import optimize
from agentic_jade.entrypoints.api import make_advisor

PREVIOUS_RUNS = 3


@dataclass(frozen=True)
class Arm:
    label: str
    advisor: str
    history_distance: float | None
    """How far the optimum of the previous runs lies from the current one, as a share of the half range."""


ARMS = [
    Arm("plain JADE", "plain", None),
    Arm("{a}, no history", "{a}", None),
    Arm("{a}, history from the same optimum", "{a}", 0.0),
    Arm("{a}, history from a near variant", "{a}", 0.02),
    Arm("{a}, history from a far variant", "{a}", 0.8),
]


def run_benchmark(*, functions: list[str], dim: int, budget: int, repeats: int, advisor: str,
                  model: str | None = None, base_url: str | None = None) -> str:
    """Return a Markdown table: median error, and in how many repeats the arm beat plain JADE."""
    lines = [f"| Function | Arm | Median error at {budget} | Median error at {budget // 5} | Beats plain at end |",
             "|---|---|---|---|---|"]
    for name in functions:
        baseline: list[float] = []
        for arm in ARMS:
            source = arm.advisor.format(a=advisor)
            job = partial(_error, name, dim, budget, source, model, base_url if source == "llm" else None, arm.history_distance)
            with ProcessPoolExecutor() as pool:
                pairs = list(pool.map(job, range(repeats)))
            final, early = [p[0] for p in pairs], [p[1] for p in pairs]
            baseline = baseline or final
            wins = "" if source == "plain" else f"{sum(a < b for a, b in zip(final, baseline))}/{repeats}"
            lines.append(f"| {name} | {arm.label.format(a=advisor)} | {np.median(final):.2e} |"
                         f" {np.median(early):.2e} | {wins} |")
    return "\n".join(lines)


def _error(name: str, dim: int, budget: int, advisor: str, model: str | None, base_url: str | None,
           distance: float | None, repeat: int) -> tuple[float, float]:
    function, half = FUNCTIONS[name]
    setup = np.random.default_rng([repeat, 1])
    # Rosenbrock's minimum already sits at one, not at the centre; the shift stays small enough for both.
    shift = setup.uniform(-0.4, 0.4, dim) * half
    bounds = np.full(dim, half)
    problem = Problem(f"{name}-now", -bounds, bounds, family=name, description=f"{name} test function, shifted")
    with tempfile.TemporaryDirectory() as folder:
        history = SqliteHistory(Path(folder) / "history.db")
        if distance is not None:
            step = setup.choice([-1.0, 1.0], dim) * distance * half
            old = shift + step if distance < 0.1 else np.where(shift > 0, shift - abs(step), shift + abs(step))
            for i in range(PREVIOUS_RUNS):
                optimize(Problem(f"{name}-before", -bounds, bounds, family=name), shifted(function, old),
                         stop=StopRule(budget), advisor=make_advisor("plain"), history=history, seed=1000 * repeat + i)
        result = optimize(problem, shifted(function, shift), stop=StopRule(budget), advisor=make_advisor(advisor, model, base_url),
                          history=history, seed=repeat)
    early = min(value for evals, value in result.trace if evals <= max(budget // 5, result.trace[0][0]))
    return result.fitness, early
