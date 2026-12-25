"""BR-ADV-001..004 and BR-HIST-001..002."""

import numpy as np
import pytest
from helpers import MemoryHistory, problem, run_record

from agentic_jade.common.errors import AdvisorError, InvalidProblem
from agentic_jade.core.advisors import FallbackAdvisor, PlainAdvisor, RuleAdvisor
from agentic_jade.core.functions import sphere
from agentic_jade.core.limits import limit_review, limit_start, paper_population
from agentic_jade.core.models import HyperParams, ReviewPlan, Snapshot, StartPlan, StopRule
from agentic_jade.core.optimizer import optimize


class Scripted:
    source = "scripted"

    def __init__(self, start=None, review=None):
        self.start = start or StartPlan(HyperParams(20), 0.5, "start")
        self.plan = review or ReviewPlan("same")
        self.seen_runs, self.snapshots = [], []

    def plan_start(self, problem, stop, runs):
        self.seen_runs = runs
        return self.start

    def review(self, problem, snapshot, decisions):
        self.snapshots.append(snapshot)
        return self.plan


class Failing:
    source = "llm"

    def __init__(self, permanent):
        self.permanent, self.calls = permanent, 0

    def plan_start(self, *_):
        self.calls += 1
        raise AdvisorError("down", permanent=self.permanent)

    review = plan_start


@pytest.mark.parametrize("budget", [20, 199, 1000, 1003])
@pytest.mark.parametrize("restart", [0.0, 0.5])
def test_never_exceeds_the_budget(budget, restart):
    seen = []

    def count(x):
        seen.append(len(x))
        return sphere(x) + 1

    result = optimize(problem(), count, stop=StopRule(budget), seed=0,
                      advisor=Scripted(review=ReviewPlan("r", restart_fraction=restart)))
    assert sum(seen) == result.evals == budget


def test_reviews_are_applied_and_recorded():
    advisor = Scripted(review=ReviewPlan("shake", mu_f=0.9, restart_fraction=0.25))
    result = optimize(problem(), sphere, stop=StopRule(1000), advisor=advisor, reviews=3, seed=0)
    assert [d.stage for d in result.decisions] == ["start"] + ["review"] * 3
    assert result.decisions[1].applied == {"mu_f": 0.9, "restarted_points": 5}
    assert [s.evals for s in advisor.snapshots] == [250, 500, 750]


def test_second_run_starts_from_the_first():
    history = MemoryHistory()
    first = optimize(problem(), sphere, stop=StopRule(2000), advisor=Scripted(), history=history, seed=0)
    advisor = Scripted()
    second = optimize(problem(), sphere, stop=StopRule(20), advisor=advisor, history=history, seed=1)
    assert first.warm_started == 0 and second.warm_started > 0
    assert len(advisor.seen_runs) == 1
    assert second.fitness <= first.fitness


def test_old_values_are_never_trusted():
    """The objective changed since the stored run; the seeded points must be scored again."""
    history = MemoryHistory()
    optimize(problem(), sphere, stop=StopRule(1000), advisor=Scripted(), history=history, seed=0)
    result = optimize(problem(), lambda x: sphere(x) + 100, stop=StopRule(1000), advisor=Scripted(), history=history, seed=0)
    assert result.fitness >= 100


def test_interrupted_run_is_remembered():
    history, calls = MemoryHistory(), []

    def breaks(x):
        calls.append(1)
        if len(calls) > 5:
            raise RuntimeError("simulator crashed")
        return sphere(x)

    with pytest.raises(RuntimeError):
        optimize(problem(), breaks, stop=StopRule(1000), advisor=Scripted(), history=history)
    assert history.records[0].status == "interrupted" and history.records[0].population


def test_only_the_given_runs_are_used():
    history, advisor = MemoryHistory([run_record([([1, 1, 1], 3)])]), Scripted()
    chosen = run_record([([2, 2, 2], 12)])
    optimize(problem(), sphere, stop=StopRule(100), advisor=advisor, history=history, previous=[chosen], seed=0)
    assert advisor.seen_runs == [chosen]
    assert len(history.records) == 2


def test_run_leaves_its_whole_population_and_progress():
    history = MemoryHistory()
    result = optimize(problem(day="2026-12-24"), sphere, stop=StopRule(1000), advisor=Scripted(), history=history, seed=0)
    [record] = history.records
    assert record.day == "2026-12-24"
    assert [q.fitness for q in record.population] == result.population_values.tolist()
    assert len(record.population) == 20 and len(record.progress) == 8
    assert record.progress[0][0] == 20 and record.progress[-1] == (1000, result.fitness)


def test_target_stops_early():
    assert optimize(problem(), sphere, stop=StopRule(5000, target=1.0), advisor=PlainAdvisor(), seed=0).evals < 5000


@pytest.mark.parametrize("offset", [100.0, -10_000.0])
def test_stops_at_the_wanted_improvement(offset):
    result = optimize(problem(), lambda x: sphere(x) + offset, stop=StopRule(5000, improvement=0.05),
                      previous=[run_record([([5, 5, 5], 75)])], advisor=RuleAdvisor(), seed=0)
    if offset > 0:
        assert result.stop_reason == "improvement" and result.evals < 5000
        assert result.fitness <= 0.95 * result.initial_fitness < result.trace[-2][1]
    else:  # nothing is 5% better than the start, so only the budget ends the run
        assert result.stop_reason == "budget" and result.evals == 5000


def test_improvement_of_a_negative_value():
    result = optimize(problem(), lambda x: 50 * sphere(x) - 10_000, stop=StopRule(5000, improvement=0.01),
                      previous=[run_record([([5, 5, 5], 75)])], advisor=RuleAdvisor(), seed=0)
    assert result.initial_fitness < 0 and result.stop_reason == "improvement"
    assert result.fitness <= 1.01 * result.initial_fitness


def test_improvement_counts_from_the_first_value_when_the_initial_population_fails():
    calls = []

    def fails_first(x):
        calls.append(1)
        return np.full(len(x), np.inf) if len(calls) == 1 else sphere(x) + 100

    result = optimize(problem(), fails_first, stop=StopRule(5000, improvement=0.05),
                      previous=[run_record([([5, 5, 5], 75)])], advisor=RuleAdvisor(), seed=0)
    assert np.isfinite(result.initial_fitness) and result.stop_reason == "improvement"


def test_first_run_ignores_the_improvement_rule():
    def cost(x):
        return sphere(x) + 100

    unrelated = [run_record([([5, 5, 5], 75)], name="other")]
    for previous in ([], unrelated):
        result = optimize(problem(), cost, stop=StopRule(1000, improvement=0.05), advisor=RuleAdvisor(),
                          previous=previous, seed=0)
        assert result.stop_reason == "budget" and result.evals == 1000


def test_improvement_must_be_positive():
    for value in (0.0, -1.0, float("nan")):
        with pytest.raises(InvalidProblem):
            optimize(problem(), sphere, stop=StopRule(100, improvement=value), advisor=PlainAdvisor())


def test_same_seed_same_result():
    a, b = (optimize(problem(), sphere, stop=StopRule(500), advisor=RuleAdvisor(), seed=3) for _ in range(2))
    assert a.fitness == b.fitness and (a.x == b.x).all()


@pytest.mark.parametrize(("permanent", "calls"), [(True, 1), (False, 5)])
def test_run_goes_on_when_the_llm_fails(permanent, calls):
    llm = Failing(permanent)
    result = optimize(problem(), sphere, stop=StopRule(1000), advisor=FallbackAdvisor(llm, RuleAdvisor()), seed=0)
    assert llm.calls == calls
    assert all(d.source == "rules (llm failed: down)" for d in result.decisions)


def test_values_out_of_range_are_limited_and_reported():
    wild = StartPlan(HyperParams(10_000, p=float("nan"), c=9, mu_cr=-1, mu_f=0), 3.0, "")
    plan, limited = limit_start(wild, dim=5, budget=1000)
    assert plan.params == HyperParams(50, 0.05, 0.5, 0.0, 0.1) and plan.seed_fraction == 0.5
    assert limited == ["pop_size", "p", "c", "mu_cr", "mu_f", "seed_fraction"]
    review, limited = limit_review(ReviewPlan("", p=2, mu_cr=float("inf"), restart_fraction=float("nan")))
    assert (review.p, review.c, review.mu_cr, review.restart_fraction) == (0.5, None, None, 0.0)
    assert limited == ["p", "mu_cr", "restart_fraction"]


def test_paper_population():
    assert [paper_population(d) for d in (2, 10, 30, 100, 1000)] == [30, 30, 100, 400, 400]


def snapshot(**changes):
    values = {
        "evals": 500, "budget": 1000, "generation": 20, "best": 1.0, "median": 1.0, "diversity": 1e-6,
        "mu_cr": 0.5, "mu_f": 0.5, "p": 0.05, "c": 0.1, "segment_start_best": 1.0,
        "segment_success_rate": 0.0, "generations_without_improvement": 10}
    return Snapshot(**(values | changes))


def test_rules_restart_only_a_collapsed_stalled_search():
    rules = RuleAdvisor()
    assert rules.review(problem(), snapshot(), []).restart_fraction == 0.5
    assert rules.review(problem(), snapshot(diversity=0.2), []).restart_fraction == 0
    assert rules.review(problem(), snapshot(segment_start_best=2.0), []).restart_fraction == 0


def test_bad_settings_are_rejected():
    with pytest.raises(InvalidProblem):
        optimize(problem(), sphere, stop=StopRule(5), advisor=PlainAdvisor())
    with pytest.raises(InvalidProblem):
        problem(half=-1.0)
    with pytest.raises(InvalidProblem):
        problem(half=np.inf)
