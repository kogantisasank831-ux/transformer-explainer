"""JADE (Zhang and Sanderson, 2009), advanced one generation at a time so it can be steered between generations.

BR-JADE-001..005. The algorithm follows Table I of the paper.
"""

from __future__ import annotations

import numpy as np

from agentic_jade.common.errors import InvalidProblem
from agentic_jade.core.models import Array, BatchObjective, HyperParams, Problem

MIN_POPULATION = 4
_SCALE = 0.1  # spread of the CR and F draws, fixed in the paper


class Jade:
    def __init__(self, problem: Problem, params: HyperParams, evaluate: BatchObjective,
                 rng: np.random.Generator) -> None:
        if params.pop_size < MIN_POPULATION:
            raise InvalidProblem(f"JADE needs a population of at least {MIN_POPULATION}")
        self.problem = problem
        self.pop_size = params.pop_size
        self.p, self.c = params.p, params.c
        self.mu_cr, self.mu_f = params.mu_cr, params.mu_f
        self.use_archive = params.use_archive
        self.rng = rng
        self._evaluate = evaluate
        self.x: Array = np.empty((0, problem.dim))
        self.fitness: Array = np.empty(0)
        self.archive: Array = np.empty((0, problem.dim))
        self.evals = 0
        self.failed_evals = 0
        self.generation = 0
        self.last_improvement = 0
        self.initial_best = np.inf
        self.trials = 0
        self.successes = 0
        self.mu_history: list[tuple[float, float]] = []

    @property
    def best(self) -> float:
        return float(self.fitness.min())

    @property
    def best_x(self) -> Array:
        return self.x[int(self.fitness.argmin())].copy()

    @property
    def improvement(self) -> float:
        """How much better the best value is than at the start, as a share of the size of that value."""
        if not np.isfinite(self.initial_best) or self.initial_best == 0:
            return 0.0
        return (self.initial_best - self.best) / abs(self.initial_best)

    @property
    def diversity(self) -> float:
        """Mean standard deviation per variable, as a share of its range. Uniform sampling gives about 0.29."""
        return float((self.x.std(axis=0) / (self.problem.upper - self.problem.lower)).mean())

    def evaluate(self, x: Array) -> Array:
        """BR-JADE-005: anything that is not a finite number counts as the worst possible value."""
        values = np.asarray(self._evaluate(x), dtype=float).reshape(-1)
        if len(values) != len(x):
            raise InvalidProblem(f"the objective returned {len(values)} values for {len(x)} candidates")
        self.evals += len(x)
        finite = np.isfinite(values)
        self.failed_evals += int((~finite).sum())
        return np.where(finite, values, np.inf)

    def initialize(self, population: Array) -> None:
        if population.shape != (self.pop_size, self.problem.dim):
            raise InvalidProblem("the initial population has the wrong shape")
        self.fitness = self.evaluate(population)
        self.x = population.copy()
        self.initial_best = self.best

    def step(self, max_evals: int) -> None:
        """Run one generation. If fewer evaluations than individuals are left, only that many are tried."""
        n = min(self.pop_size, max_evals)
        if n <= 0:
            return
        rng, x = self.rng, self.x[:n]
        cr = np.clip(rng.normal(self.mu_cr, _SCALE, n), 0.0, 1.0)
        f = self._draw_f(n)
        trial = self._crossover(x, self._mutate(n, f), cr)
        trial_fitness = self.evaluate(trial)

        better = trial_fitness < self.fitness[:n]
        if trial_fitness.min() < self.best:
            self.last_improvement = self.generation + 1
        if self.use_archive:
            self._add_to_archive(x[better])
        self.x[:n][better] = trial[better]
        self.fitness[:n][better] = trial_fitness[better]
        self._adapt(cr[better], f[better])
        if not np.isfinite(self.initial_best):  # the whole initial population failed
            self.initial_best = self.best

        self.generation += 1
        self.trials += n
        self.successes += int(better.sum())
        self.mu_history.append((self.mu_cr, self.mu_f))

    def restart_worst(self, fraction: float, max_evals: int) -> int:
        """Replace the worst part of the population by random points. The best half is never touched."""
        n = min(round(self.pop_size * fraction), self.pop_size // 2, max_evals)
        if n <= 0:
            return 0
        worst = np.argsort(self.fitness, kind="stable")[-n:]
        fresh = self.rng.uniform(self.problem.lower, self.problem.upper, (n, self.problem.dim))
        fresh_fitness = self.evaluate(fresh)
        if fresh_fitness.min() < self.best:
            self.last_improvement = self.generation
        self.x[worst], self.fitness[worst] = fresh, fresh_fitness
        self.archive = self.archive[:0]
        return n

    def _draw_f(self, n: int) -> Array:
        """Cauchy draws: redrawn while not positive, cut to 1 above."""
        f = self.mu_f + _SCALE * self.rng.standard_cauchy(n)
        while (bad := f <= 0).any():
            f[bad] = self.mu_f + _SCALE * self.rng.standard_cauchy(int(bad.sum()))
        return np.minimum(f, 1.0)

    def _mutate(self, n: int, f: Array) -> Array:
        """DE/current-to-pbest/1, with r2 taken from the population and the archive together."""
        rng, index = self.rng, np.arange(n)
        top = max(2, round(self.p * self.pop_size))
        pbest = np.argsort(self.fitness, kind="stable")[:top][rng.integers(0, top, n)]
        r1 = rng.integers(0, self.pop_size - 1, n)
        r1 += r1 >= index
        union = np.vstack([self.x, self.archive])
        r2 = rng.integers(0, len(union), n)
        while (clash := (r2 == index) | (r2 == r1)).any():
            r2[clash] = rng.integers(0, len(union), int(clash.sum()))

        x, scale = self.x[:n], f[:, None]
        v = x + scale * (self.x[pbest] - x) + scale * (self.x[r1] - union[r2])
        lower, upper = self.problem.lower, self.problem.upper
        v = np.where(v < lower, (lower + x) / 2, v)
        return np.where(v > upper, (upper + x) / 2, v)

    def _crossover(self, x: Array, v: Array, cr: Array) -> Array:
        take = self.rng.random(x.shape) < cr[:, None]
        take[np.arange(len(x)), self.rng.integers(0, x.shape[1], len(x))] = True
        return np.where(take, v, x)

    def _add_to_archive(self, parents: Array) -> None:
        self.archive = np.vstack([self.archive, parents])
        if len(self.archive) > self.pop_size:
            keep = self.rng.choice(len(self.archive), self.pop_size, replace=False)
            self.archive = self.archive[keep]

    def _adapt(self, cr: Array, f: Array) -> None:
        """Move the means towards what worked. Without a success they stay as they are."""
        if len(cr):
            self.mu_cr = (1 - self.c) * self.mu_cr + self.c * float(cr.mean())
            self.mu_f = (1 - self.c) * self.mu_f + self.c * float((f**2).sum() / f.sum())
