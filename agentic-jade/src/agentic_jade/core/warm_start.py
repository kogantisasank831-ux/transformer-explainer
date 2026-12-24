"""Build the initial population from the best points of previous runs (BR-WARM-001..004)."""

from __future__ import annotations

from itertools import zip_longest

import numpy as np

from agentic_jade.core.models import Array, Elite, Problem, RunRecord

MIN_DISTANCE = 0.01  # closer than this (RMS, as a share of the range) counts as the same point
JITTER = (0.001, 0.1)  # spread of the points placed around a previous solution, as a share of the range
ELITES_PER_RUN = 10


def relevant_runs(problem: Problem, runs: list[RunRecord]) -> list[RunRecord]:
    """BR-WARM-001: same problem first (best first), then the same family (newest first)."""
    usable = [r for r in runs if r.dim == problem.dim]
    same = sorted((r for r in usable if r.problem == problem.name), key=lambda r: r.best_fitness)
    family = [r for r in usable if problem.family and r.family == problem.family and r.problem != problem.name]
    return same + sorted(family, key=lambda r: (r.created_at, r.run_id or 0), reverse=True)


def pick_elites(problem: Problem, runs: list[RunRecord], limit: int) -> Array:
    """Distinct previous solutions that fit the current bounds, most promising first."""
    same = [e for r in runs if r.problem == problem.name for e in r.elites]
    same.sort(key=lambda e: e.fitness)
    # Values from another problem are not comparable, so its runs take turns instead of being ranked.
    others = zip_longest(*(r.elites for r in runs if r.problem != problem.name))
    candidates = same + [e for turn in others for e in turn if e is not None]

    chosen: list[Array] = []
    for elite in candidates:
        if len(chosen) >= limit:
            break
        x = np.asarray(elite.x, dtype=float)
        inside = np.isfinite(x).all() and (x >= problem.lower).all() and (x <= problem.upper).all()
        if inside and _is_new(x, chosen, problem):
            chosen.append(x)
    return np.array(chosen).reshape(-1, problem.dim)


def initial_population(problem: Problem, runs: list[RunRecord], pop_size: int, seed_fraction: float,
                       rng: np.random.Generator) -> tuple[Array, int]:
    """Return the population and how many of its points come from previous runs.

    The seeded part holds previous solutions and, when there are too few distinct ones, points placed
    around them. The rest is uniform random, so the search can still leave an outdated region.
    """
    population = rng.uniform(problem.lower, problem.upper, (pop_size, problem.dim))
    slots = int(pop_size * seed_fraction)
    elites = pick_elites(problem, relevant_runs(problem, runs), slots)
    if not len(elites):
        return population, 0
    population[: len(elites)] = elites
    extra = slots - len(elites)
    if extra > 0:
        centers = elites[np.arange(extra) % len(elites)]
        # How far the optimum moved since is unknown, so every point draws its own spread, log-uniformly.
        spread = np.exp(rng.uniform(np.log(JITTER[0]), np.log(JITTER[1]), (extra, 1)))
        noise = rng.normal(0.0, spread, centers.shape) * (problem.upper - problem.lower)
        population[len(elites) : slots] = np.clip(centers + noise, problem.lower, problem.upper)
    return population, slots


def elites_of(problem: Problem, x: Array, fitness: Array) -> list[Elite]:
    """The best distinct points of a population, to be stored for later runs."""
    chosen: list[Array] = []
    elites: list[Elite] = []
    for i in np.argsort(fitness, kind="stable"):
        if len(elites) >= ELITES_PER_RUN or not np.isfinite(fitness[i]):
            break
        if _is_new(x[i], chosen, problem):
            chosen.append(x[i])
            elites.append(Elite(x[i].tolist(), float(fitness[i])))
    return elites


def _is_new(x: Array, chosen: list[Array], problem: Problem) -> bool:
    scale = problem.upper - problem.lower
    return all(np.sqrt((((x - other) / scale) ** 2).mean()) >= MIN_DISTANCE for other in chosen)
