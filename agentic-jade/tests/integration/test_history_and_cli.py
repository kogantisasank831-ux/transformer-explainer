"""The SQLite history and the command line, end to end."""

import json
from pathlib import Path

import pytest
from helpers import problem, run_record

import agentic_jade
from agentic_jade.adapters.sqlite_history import SCHEMA, SqliteHistory
from agentic_jade.core.functions import sphere
from agentic_jade.entrypoints.bench import run_benchmark
from agentic_jade.entrypoints.cli import main


def test_record_survives_the_round_trip(tmp_path):
    history = SqliteHistory(tmp_path / "sub" / "h.db")
    record = run_record([([1, 2, 3], 0.5)], family="f")
    run_id = history.save(record)
    [loaded] = history.runs(3, "p", "f")
    assert loaded.run_id == run_id and loaded.created_at
    assert loaded.elites == record.elites and loaded.params == record.params


def test_lookup_by_problem_and_family(tmp_path):
    history = SqliteHistory(tmp_path / "h.db")
    for name, family in (("a", "f"), ("b", "f"), ("c", ""), ("d", "")):
        history.save(run_record([([1, 2, 3], 0.5)], name=name, family=family))
    assert [r.problem for r in history.runs(3, "a", "f")] == ["a", "b"]
    assert [r.problem for r in history.runs(3, "c", "")] == ["c"]
    assert history.runs(4, "a", "f") == []


def test_python_api_learns_from_the_previous_run(tmp_path):
    def run(seed):
        return agentic_jade.minimize(lambda x: float((x**2).sum()), [-5, -5], [5, 5], name="bowl", budget=300,
                                     advisor="rules", history=tmp_path / "h.db", seed=seed)
    first, second = run(1), run(2)
    assert first.warm_started == 0 and second.warm_started > 0


def test_without_credentials_the_run_finishes_on_the_rules(tmp_path, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    p = problem()
    result = agentic_jade.minimize(sphere, p.lower, p.upper, name="p", budget=300, history=None, vectorized=True)
    assert result.evals == 300
    assert "no Claude credentials" in result.decisions[0].source


def test_cli_runs_your_own_objective(tmp_path, monkeypatch, capsys):
    (tmp_path / "my_cli_objective.py").write_text("def cost(x):\n    return sum(v * v for v in x)\n")
    monkeypatch.chdir(tmp_path)
    command = ["run", "my_cli_objective:cost", "--lower", "-1", "--upper", "1", "2", "--budget", "200",
               "--advisor", "rules", "--seed", "1", "--json"]
    assert main(command) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["evaluations"] == 200 and len(output["x"]) == 2
    assert main(["history"]) == 0
    assert "my_cli_objective:cost (2 variables)" in capsys.readouterr().out


@pytest.mark.parametrize("command", [
    ["run", "nothing", "--budget", "100"],
    ["run", "no_such_module:f", "--budget", "100"],
    ["run", "json:dumps", "--budget", "100"],
    ["run", "sphere", "--lower", "1", "2", "--dim", "3", "--budget", "100"],
    ["history", "--history", "/nonexistent/h.db"],
    ["bench", "--functions", "nope"],
])
def test_cli_explains_mistakes(command, capsys):
    assert main(command) == 2
    assert capsys.readouterr().err.startswith("error: ")


def test_benchmark_makes_a_row_for_every_arm():
    table = run_benchmark(functions=["sphere"], dim=2, budget=200, repeats=2, advisor="rules")
    assert table.count("\n") == 6


def test_schema_file_matches_the_code():
    contract = Path(__file__).resolve().parents[2] / "contracts" / "run_history.sql"
    assert contract.read_text().endswith(SCHEMA)
