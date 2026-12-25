"""Build generation 0 from the plant's current settings and the best points of previous runs (BR-WARM-001..006)."""

from __future__ import annotations

import math
from collections.abc import Iterator
from itertools import chain, zip_longest

import numpy as np

from agentic_jade.common.errors import InvalidProblem
from agentic_jade.core.models import Array, Point, Problem, RunRecord, check_day

MIN_DISTANCE = 0.01  # closer than this (RMS, as a share of the range) counts as the same point
JITTER = (0.001, 0.1)  # spread of the points placed around a previous solution, as a share of the range


def is_comparable(problem: Problem, run: RunRecord) -> bool:
    """Values can be ranked against each other only within one problem and one simulation day."""
    return run.problem == problem.name and run.day == problem.day and math.isfinite(run.best_fitness)


def relevant_runs(problem: Problem, runs: list[RunRecord]) -> list[RunRecord]:
    """BR-WARM-001: this day (best first), then other days, then the family (both newest first)."""
    def newest(run: RunRecord) -> tuple[str, str, int]:
        return run.day, run.created_at, run.run_id or 0

    usable = [r for r in runs if r.dim == problem.dim and r.maximize == problem.maximize]
    same_day = sorted((r for r in usable if is_comparable(problem, r)), key=lambda r: r.best_fitness)
    other_days = [r for r in usable if r.problem == problem.name and not is_comparable(problem, r)]
    family = [r for r in usable if problem.family and r.family == problem.family and r.problem != problem.name]
    return same_day + sorted(other_days, key=newest, reverse=True) + sorted(family, key=newest, reverse=True)


def pick_points(problem: Problem, runs: list[RunRecord], limit: int, taken: Array | None = None) -> Array:
    """The points already taken, then distinct previous solutions that fit the bounds, most promising first."""
    ranked = sorted((q for r in runs if is_comparable(problem, r) for q in r.population), key=lambda q: q.fitness)
    others = [r for r in runs if not is_comparable(problem, r)]
    candidates = chain(ranked, _in_turns([r for r in others if r.problem == problem.name]),
                       _in_turns([r for r in others if r.problem != problem.name]))

    chosen = np.empty((0, problem.dim)) if taken is None else taken
    scale = problem.upper - problem.lower
    for point in candidates:
        if len(chosen) >= limit:
            break
        x = np.asarray(point.x, dtype=float)
        inside = np.isfinite(x).all() and (x >= problem.lower).all() and (x <= problem.upper).all()
        if inside and (np.sqrt((((chosen - x) / scale) ** 2).mean(axis=1)) >= MIN_DISTANCE).all():
            chosen = np.vstack([chosen, x])
    return chosen


def _in_turns(runs: list[RunRecord]) -> Iterator[Point]:
    """Values of different days or problems cannot be ranked, so the runs take turns, each best first."""
    for turn in zip_longest(*(r.population for r in runs)):
        yield from (point for point in turn if point is not None)


def initial_population(problem: Problem, runs: list[RunRecord], pop_size: int, seed_fraction: float,
                       rng: np.random.Generator) -> tuple[Array, int, bool]:
    """Return the population, how many of its points are seeded, and whether previous runs supplied any.

    The seeded part holds the plant's current settings, always first, then previous solutions and, when these are
    too few, points placed around both. At most half of the population holds current settings. The rest is uniform random, so the search can still leave an outdated region.
    """
    population = rng.uniform(problem.lower, problem.upper, (pop_size, problem.dim))
    current = problem.current[: pop_size // 2]
    slots = max(int(pop_size * seed_fraction), len(current))
    previous = pick_points(problem, relevant_runs(problem, runs), slots, current)
    if not len(previous):
        return population, 0, False
    population[: len(previous)] = previous
    extra = slots - len(previous)
    if extra > 0:
        centers = previous[np.arange(extra) % len(previous)]
        # How far the optimum moved since is unknown, so every point draws its own spread, log-uniformly.
        spread = np.exp(rng.uniform(np.log(JITTER[0]), np.log(JITTER[1]), (extra, 1)))
        noise = rng.normal(0.0, spread, centers.shape) * (problem.upper - problem.lower)
        population[len(previous) : slots] = np.clip(centers + noise, problem.lower, problem.upper)
    return population, slots, len(previous) > len(current)


def points_of(x: Array, fitness: Array) -> list[Point]:
    """A population as stored for later runs: best first, without points that have no finite value."""
    return [Point(x[i].tolist(), float(fitness[i])) for i in np.argsort(fitness, kind="stable")
            if np.isfinite(fitness[i])]


def provided_population(problem: Problem, x: Array, values: Array | None = None, day: str = "") -> RunRecord:
    """Wrap a population that the caller brings along, so that it is treated like a stored run."""
    x = np.atleast_2d(np.asarray(x, dtype=float))
    if x.shape[1] != problem.dim or not len(x) or not np.isfinite(x).all():
        raise InvalidProblem(f"the previous population needs rows of {problem.dim} finite numbers")
    if values is not None and problem.maximize:
        values = -np.asarray(values, dtype=float)
    if values is None:  # keep the caller's order; without values nothing can be ranked
        points, best = [Point(row.tolist(), math.nan) for row in x], math.nan
    else:
        values = np.asarray(values, dtype=float).reshape(-1)
        if len(values) != len(x):
            raise InvalidProblem(f"{len(x)} previous points came with {len(values)} values")
        points = points_of(x, values)
        best = points[0].fitness if points else math.nan
    return RunRecord(
        problem=problem.name, family=problem.family, lower=problem.lower.tolist(), upper=problem.upper.tolist(),
        budget=0, evals=0, seed=None, status="provided", best_fitness=best, params=None, learned_mu_cr=math.nan,
        learned_mu_f=math.nan, warm_started=0, population=points, decisions=[], day=check_day(day) if day else "",
        maximize=problem.maximize)
