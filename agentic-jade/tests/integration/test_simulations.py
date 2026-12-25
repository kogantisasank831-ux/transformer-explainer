"""Slow, failing, parallel simulations, and the plant example."""

import os

import numpy as np
import plant
import pytest

from agentic_jade import SimulationFailed, optimize
from agentic_jade.common.errors import InvalidProblem
from agentic_jade.core.models import Problem
from agentic_jade.entrypoints.api import SqliteHistory
from agentic_jade.entrypoints.cli import main

GOOD = [674.7, 624.03, 658.56, 633.02, 639.13, 637.13, 0.07, 0.04, 51.13, 0.6, 2.16, 2.31]


def half_fails(x, day=None):
    if x[0] > 0:
        raise SimulationFailed("no steady state")
    return float((x**2).sum())


def has_a_bug(x):
    raise KeyError("oops")


def crashes(x):
    os._exit(1)


def run(objective, **options):
    settings = {"name": "sim", "budget": 200, "improvement": None, "advisor": "rules", "history": None, "seed": 1} | options
    return optimize(objective, [-5, -5], [5, 5], **settings)


@pytest.mark.parametrize("workers", [1, 2])
def test_failed_simulations_count_as_worst_and_are_counted(tmp_path, workers):
    result = run(half_fails, workers=workers, history=tmp_path / "h.db")
    assert result.x[0] <= 0 and np.isfinite(result.fitness)
    [record] = SqliteHistory(tmp_path / "h.db").latest()
    assert 0 < record.failed_evals < 200


def test_workers_do_not_change_the_result():
    assert run(half_fails, workers=1).fitness == run(half_fails, workers=2).fitness


@pytest.mark.parametrize("workers", [1, 2])
def test_a_bug_in_the_simulation_is_not_hidden(workers):
    with pytest.raises(KeyError):
        run(has_a_bug, workers=workers)


def test_a_crashing_simulator_ends_the_run_not_python():
    with pytest.raises(Exception, match="terminated abruptly"):
        run(crashes, workers=2)


def test_worker_mistakes_are_explained():
    with pytest.raises(InvalidProblem, match="top level"):
        run(lambda x: 0.0, workers=2)
    with pytest.raises(InvalidProblem, match="worker"):
        run(half_fails, workers=0)
    with pytest.raises(InvalidProblem, match="vectorized"):
        run(half_fails, workers=2, vectorized=True)


def test_plant_gives_a_sensible_steady_state():
    state = plant.simulate(GOOD, "2026-12-24")
    assert state["profit"] == pytest.approx(1208, abs=5)
    assert plant.cost(GOOD, "2026-12-24") == pytest.approx(-state["profit"])


def test_good_plant_settings_can_be_dangerous_on_another_day():
    """Two weeks earlier the catalyst was fresher, so the same settings overheat it."""
    with pytest.raises(SimulationFailed, match="ran away"):
        plant.cost(GOOD, "2026-12-10")


def test_plant_loses_no_material():
    flows, _ = plant._bed([20.0, 1.0, 0.5, 60.0], 620.0, 620.0, 3.0, 1.0)
    assert sum(flows) == pytest.approx(81.5)


def test_plant_integration_is_fine_enough(monkeypatch):
    coarse = plant.simulate(GOOD, "2026-12-24")["profit"]
    monkeypatch.setattr(plant, "STEPS", 4 * plant.STEPS)
    assert plant.simulate(GOOD, "2026-12-24")["profit"] == pytest.approx(coarse, rel=1e-4)


def test_hot_plant_runs_away():
    hot = [700.0] * 6 + [0.0, 0.0, 80.0, 0.1, 12.0, 3.0]
    with pytest.raises(SimulationFailed, match="ran away"):
        plant.cost(hot)


def test_plant_on_the_command_line_uses_yesterdays_population(tmp_path, capsys):
    base = ["run", "plant:cost", "--pass-day", "--workers", "2", "--budget", "60", "--improvement", "0", "--advisor", "rules",
            "--seed", "1", "--history", str(tmp_path / "h.db")]
    assert main([*base, "--day", "2026-12-23"]) == 0
    assert main([*base, "--day", "2026-12-24", "--previous", "2026-12-23"]) == 0
    assert "seeded_points=5" in capsys.readouterr().out
    problem = Problem("plant:cost", np.array(plant.LOWER), np.array(plant.UPPER), day="2026-12-24")
    assert [r.day for r in SqliteHistory(tmp_path / "h.db").runs(problem)] == ["2026-12-24", "2026-12-23"]
