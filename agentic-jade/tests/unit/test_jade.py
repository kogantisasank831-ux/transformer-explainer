"""BR-JADE-001..005."""

import numpy as np
import pytest
from helpers import problem

from agentic_jade.common.errors import InvalidProblem
from agentic_jade.core.functions import FUNCTIONS, sphere
from agentic_jade.core.jade import Jade
from agentic_jade.core.models import HyperParams, Problem


def make(evaluate=sphere, pop=20, dim=3, seed=0, **params):
    p, rng = problem(dim), np.random.default_rng(seed)
    jade = Jade(p, HyperParams(pop, **params), evaluate, rng)
    jade.initialize(rng.uniform(p.lower, p.upper, (pop, dim)))
    return jade


# Table IV of the paper, 30 variables, mean of 50 runs with and without the archive.
@pytest.mark.parametrize(("name", "generations", "archive", "paper"), [
    ("rastrigin", 1000, False, 1.0e-4), ("rastrigin", 1000, True, 1.4e-4),
    ("ackley", 500, False, 8.2e-10), ("ackley", 500, True, 3.0e-9),
])
def test_matches_the_paper(name, generations, archive, paper):
    function, half = FUNCTIONS[name]
    results = []
    for seed in range(5):
        rng = np.random.default_rng(seed)
        jade = Jade(Problem(name, np.full(30, -half), np.full(30, half)),
                    HyperParams(100, use_archive=archive), function, rng)
        jade.initialize(rng.uniform(-half, half, (100, 30)))
        for _ in range(generations):
            jade.step(100)
        results.append(jade.best)
    assert paper / 5 < np.mean(results) < paper * 5


def test_best_never_gets_worse_and_points_stay_inside():
    jade, best = make(), np.inf
    for _ in range(100):
        jade.step(20)
        assert jade.best <= best
        best = jade.best
        assert (np.abs(jade.x) <= 10).all()
        assert len(jade.archive) <= jade.pop_size
        assert np.allclose(sphere(jade.x), jade.fitness)


def test_points_outside_move_halfway_to_the_bound():
    jade = make(mu_f=1.0)
    jade.x[:] = 9.0
    jade.x[1:4] = [[-9.0] * 3, [9.5] * 3, [0.0] * 3]
    for _ in range(50):
        v = jade._mutate(20, np.ones(20))
        assert (np.abs(v) <= 10).all()


def test_means_move_towards_what_worked():
    jade = make(c=0.1)
    jade._adapt(np.array([0.9, 0.7]), np.array([0.4, 0.8]))
    assert jade.mu_cr == pytest.approx(0.9 * 0.5 + 0.1 * 0.8)
    assert jade.mu_f == pytest.approx(0.9 * 0.5 + 0.1 * (0.16 + 0.64) / 1.2)
    before = jade.mu_cr, jade.mu_f
    jade._adapt(np.array([]), np.array([]))
    assert (jade.mu_cr, jade.mu_f) == before


def test_archive_holds_replaced_parents_only_when_enabled():
    with_archive, without = make(), make(use_archive=False)
    for _ in range(5):
        with_archive.step(20)
        without.step(20)
    assert len(with_archive.archive) and not len(without.archive)


def test_partial_generation_uses_only_what_is_left():
    jade = make()
    jade.step(7)
    assert jade.evals == 27


def test_nan_counts_as_worst():
    jade = make(lambda x: np.where(x[:, 0] > 0, np.nan, sphere(x)))
    for _ in range(30):
        jade.step(20)
    assert np.isfinite(jade.best) and jade.best_x[0] <= 0


def test_restart_keeps_the_best_half():
    jade = make()
    for _ in range(20):
        jade.step(20)
    kept = np.sort(jade.fitness)[:10]
    assert jade.restart_worst(0.9, 1000) == 10
    assert np.allclose(np.sort(jade.fitness)[:10], kept) or jade.best < kept[0]
    assert set(kept) <= set(jade.fitness)
    assert jade.restart_worst(0.5, 3) == 3
    assert jade.restart_worst(0.0, 100) == 0


def test_one_variable_works():
    jade = make(dim=1)
    for _ in range(50):
        jade.step(20)
    assert jade.best < 1e-6


def test_wrong_sizes_are_rejected():
    with pytest.raises(InvalidProblem):
        make(lambda x: np.zeros(3))
    with pytest.raises(InvalidProblem):
        make(pop=3)
