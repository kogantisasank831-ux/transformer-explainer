"""Safe ranges for every value an advisor may choose (BR-ADV-002)."""

from __future__ import annotations

import math

from agentic_jade.core.models import HyperParams, ReviewPlan, StartPlan

MIN_POP, MAX_POP = 10, 500
MIN_GENERATIONS = 20
MAX_SEED_FRACTION = 0.5
MAX_RESTART_FRACTION = 0.5
RANGES = {"p": (0.02, 0.5), "c": (0.01, 0.5), "mu_cr": (0.0, 1.0), "mu_f": (0.1, 1.0)}
MIN_BUDGET = MIN_POP * 2


def max_population(budget: int) -> int:
    """The largest population that still leaves MIN_GENERATIONS generations."""
    return max(MIN_POP, min(MAX_POP, budget // MIN_GENERATIONS))


def paper_population(dim: int) -> int:
    """The paper uses 30 up to 10 variables, 100 at 30 and 400 at 100; straight lines in between."""
    if dim <= 10:
        return 30
    if dim <= 30:
        return round(30 + (dim - 10) * 3.5)
    return round(min(400, 100 + (dim - 30) * 30 / 7))


def limit_start(plan: StartPlan, dim: int, budget: int) -> tuple[StartPlan, list[str]]:
    limited: list[str] = []
    params = plan.params
    defaults = HyperParams(pop_size=paper_population(dim))
    applied = HyperParams(
        pop_size=int(_limit("pop_size", params.pop_size, defaults.pop_size,
                            (MIN_POP, max_population(budget)), limited)),
        p=_limit("p", params.p, defaults.p, RANGES["p"], limited),
        c=_limit("c", params.c, defaults.c, RANGES["c"], limited),
        mu_cr=_limit("mu_cr", params.mu_cr, defaults.mu_cr, RANGES["mu_cr"], limited),
        mu_f=_limit("mu_f", params.mu_f, defaults.mu_f, RANGES["mu_f"], limited),
        use_archive=params.use_archive,
    )
    fraction = _limit("seed_fraction", plan.seed_fraction, 0.0, (0.0, MAX_SEED_FRACTION), limited)
    return StartPlan(applied, fraction, plan.reason), limited


def limit_review(plan: ReviewPlan) -> tuple[ReviewPlan, list[str]]:
    limited: list[str] = []

    def optional(name: str, value: float | None) -> float | None:
        if value is None:
            return None
        if not math.isfinite(value):
            limited.append(name)
            return None
        return _limit(name, value, value, RANGES[name], limited)

    return ReviewPlan(
        reason=plan.reason,
        p=optional("p", plan.p),
        c=optional("c", plan.c),
        mu_cr=optional("mu_cr", plan.mu_cr),
        mu_f=optional("mu_f", plan.mu_f),
        restart_fraction=_limit("restart_fraction", plan.restart_fraction, 0.0,
                                (0.0, MAX_RESTART_FRACTION), limited),
    ), limited


def _limit(name: str, value: float, default: float, allowed: tuple[float, float], limited: list[str]) -> float:
    low, high = allowed
    result = min(max(value if math.isfinite(value) else default, low), high)
    if result != value:
        limited.append(name)
    return result
