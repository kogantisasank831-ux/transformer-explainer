"""BR-WARM-001..006."""

import numpy as np
import pytest
from helpers import problem, run_record

from agentic_jade.common.errors import InvalidProblem
from agentic_jade.core.models import Problem
from agentic_jade.core.warm_start import (
    initial_population,
    pick_points,
    points_of,
    provided_population,
    relevant_runs,
)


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


def test_points_are_distinct_inside_the_bounds_and_ranked():
    p = problem()
    runs = [run_record([([1, 1, 1], 2), ([1, 1, 1.001], 3), ([99, 0, 0], 0)]), run_record([([5, 5, 5], 1)])]
    assert pick_points(p, runs, 10).tolist() == [[5, 5, 5], [1, 1, 1]]


def test_family_runs_take_turns():
    p = problem(name="now", family="f")
    a = run_record([([1, 1, 1], 100), ([2, 2, 2], 200)], name="a", family="f")
    b = run_record([([3, 3, 3], 1), ([4, 4, 4], 2)], name="b", family="f")
    assert pick_points(p, [a, b], 3).tolist() == [[1, 1, 1], [3, 3, 3], [2, 2, 2]]


def test_population_mixes_previous_nearby_and_random_points():
    p, rng = problem(), np.random.default_rng(0)
    population, seeded, _ = initial_population(p, [run_record([([9.9, 9.9, 9.9], 0)])], 40, 0.5, rng)
    assert seeded == 20
    assert population[0].tolist() == [9.9] * 3
    assert (np.abs(population) <= 10).all()
    near = np.abs(population - 9.9).max(axis=1) < 8
    assert near[:20].mean() > 0.9 and near[20:].mean() < 0.5


def test_no_history_or_no_share_gives_random_points():
    p = problem()
    for runs, share in (([], 0.5), ([run_record([([1, 1, 1], 0)])], 0.0)):
        assert initial_population(p, runs, 20, share, np.random.default_rng(0))[1] == 0


def test_stored_population_is_ordered_and_finite():
    points = points_of(np.array([[1.0], [2], [3]]), np.array([1.0, 0.5, np.inf]))
    assert [(q.x, q.fitness) for q in points] == [([2], 0.5), ([1], 1.0)]


def test_this_day_comes_before_newer_days():
    p = problem(day="2026-12-24")
    today = run_record([([1, 1, 1], 9)], day="2026-12-24")
    yesterday = run_record([([2, 2, 2], 0)], day="2026-12-23")
    earlier = run_record([([3, 3, 3], 0)], day="2026-12-01")
    assert relevant_runs(p, [earlier, yesterday, today]) == [today, yesterday, earlier]


def test_values_of_different_days_are_not_ranked_against_each_other():
    p = problem(day="2026-12-24")
    easy_day = run_record([([1, 1, 1], 1), ([2, 2, 2], 2)], day="2026-12-22")
    hard_day = run_record([([3, 3, 3], 100), ([4, 4, 4], 200)], day="2026-12-23")
    assert pick_points(p, [hard_day, easy_day], 3).tolist() == [[3, 3, 3], [1, 1, 1], [4, 4, 4]]


def test_provided_population_with_and_without_values():
    p = problem()
    x = [[1, 1, 1], [2, 2, 2]]
    assert pick_points(p, [provided_population(p, x, [5, 3])], 9).tolist() == [[2, 2, 2], [1, 1, 1]]
    assert pick_points(p, [provided_population(p, x)], 9).tolist() == x


@pytest.mark.parametrize(("x", "values"), [([[1, 2]], None), ([[1, 2, np.nan]], None), ([[1, 2, 3]], [1, 2])])
def test_unusable_provided_population_is_rejected(x, values):
    with pytest.raises(InvalidProblem):
        provided_population(problem(), x, values)


def test_current_settings_lead_generation_0_and_recent_runs_follow():
    p = Problem("p", [-10] * 3, [10] * 3, day="2026-12-24", current=[7, 7, 7])
    runs = [run_record([([d, d, d], 0), ([-d, -d, -d], 1)], day=f"2026-12-{10 + d}", created_at=str(d)) for d in (1, 2, 3)]
    population, seeded, _ = initial_population(p, runs, 8, 0.5, np.random.default_rng(0))
    assert seeded == 4 and population[:4].tolist() == [[7, 7, 7], [3, 3, 3], [2, 2, 2], [1, 1, 1]]


def test_current_settings_enter_even_when_nothing_is_reused():
    p = Problem("p", [-10] * 3, [10] * 3, current=[[1, 2, 3], [4, 5, 6]])
    population, seeded, _ = initial_population(p, [], 10, 0.0, np.random.default_rng(0))
    assert seeded == 2 and population[:2].tolist() == [[1, 2, 3], [4, 5, 6]]
    many = Problem("p", [-10] * 3, [10] * 3, current=np.random.default_rng(0).uniform(-9, 9, (30, 3)))
    assert initial_population(many, [], 10, 0.5, np.random.default_rng(0))[1] == 5


@pytest.mark.parametrize("current", [[1, 2], [1, 2, 11], [1, 2, float("nan")]])
def test_unusable_current_settings_are_refused(current):
    with pytest.raises(InvalidProblem):
        Problem("p", [-10] * 3, [10] * 3, current=current)
