"""BR-WARM-001..004."""

import numpy as np
from helpers import problem, run_record

from agentic_jade.core.warm_start import elites_of, initial_population, pick_elites, relevant_runs


def test_same_problem_comes_first_then_family_and_others_are_ignored():
    p = problem(name="now", family="fam")
    worse = run_record([([1, 1, 1], 5)], name="now")
    better = run_record([([2, 2, 2], 1)], name="now")
    old = run_record([([3, 3, 3], 0)], name="v1", family="fam", created_at="2026-01-01")
    new = run_record([([4, 4, 4], 9)], name="v2", family="fam", created_at="2026-02-01")
    stranger = run_record([([5, 5, 5], 0)], name="x", family="other")
    other_size = run_record([([1, 1], 0)], name="now", dim=2)
    assert relevant_runs(p, [old, worse, stranger, new, other_size, better]) == [better, worse, new, old]


def test_no_family_never_matches_other_runs_without_a_family():
    assert relevant_runs(problem(name="now"), [run_record([([1, 1, 1], 0)], name="x")]) == []


def test_elites_are_distinct_inside_the_bounds_and_ranked():
    p = problem()
    runs = [run_record([([1, 1, 1], 2), ([1, 1, 1.001], 3), ([99, 0, 0], 0)]), run_record([([5, 5, 5], 1)])]
    assert pick_elites(p, runs, 10).tolist() == [[5, 5, 5], [1, 1, 1]]


def test_family_runs_take_turns():
    p = problem(name="now", family="f")
    a = run_record([([1, 1, 1], 100), ([2, 2, 2], 200)], name="a", family="f")
    b = run_record([([3, 3, 3], 1), ([4, 4, 4], 2)], name="b", family="f")
    assert pick_elites(p, [a, b], 3).tolist() == [[1, 1, 1], [3, 3, 3], [2, 2, 2]]


def test_population_mixes_previous_nearby_and_random_points():
    p, rng = problem(), np.random.default_rng(0)
    population, seeded = initial_population(p, [run_record([([9.9, 9.9, 9.9], 0)])], 40, 0.5, rng)
    assert seeded == 20
    assert population[0].tolist() == [9.9] * 3
    assert (np.abs(population) <= 10).all()
    near = np.abs(population - 9.9).max(axis=1) < 8
    assert near[:20].mean() > 0.9 and near[20:].mean() < 0.5


def test_no_history_or_no_share_gives_random_points():
    p = problem()
    for runs, share in (([], 0.5), ([run_record([([1, 1, 1], 0)])], 0.0)):
        assert initial_population(p, runs, 20, share, np.random.default_rng(0))[1] == 0


def test_stored_elites_are_distinct_and_finite():
    x = np.array([[1.0, 1, 1], [1, 1, 1], [2, 2, 2], [3, 3, 3]])
    elites = elites_of(problem(), x, np.array([1.0, 1.0, 0.5, np.inf]))
    assert [e.x for e in elites] == [[2, 2, 2], [1, 1, 1]]
