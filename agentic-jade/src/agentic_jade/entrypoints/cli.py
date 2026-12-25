"""Command line: run, history, bench."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

from agentic_jade.adapters.sqlite_history import SqliteHistory
from agentic_jade.common.errors import AgenticJadeError, InvalidProblem
from agentic_jade.core.functions import FUNCTIONS
from agentic_jade.core.models import Decision
from agentic_jade.entrypoints.api import (
    DEFAULT_BUDGET,
    DEFAULT_HISTORY,
    DEFAULT_IMPROVEMENT,
    Population,
    Previous,
    optimize,
)
from agentic_jade.entrypoints.bench import run_benchmark


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        args.command(args)
    except AgenticJadeError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


def _run(args: argparse.Namespace) -> None:
    objective, lower, upper, vectorized = _objective(args)
    result = optimize(
        objective, lower, upper, name=args.name or args.objective, family=args.family,
        description=args.description, budget=args.budget, maximize=args.maximize,
        improvement=args.improvement / 100 if args.improvement else None, advisor=args.advisor, model=args.model, base_url=args.base_url,
        day=args.day, previous=_previous(args, len(lower)), current=_current(args), history=None if args.no_history else args.history, seed=args.seed, reviews=args.reviews,
        target=args.target, vectorized=vectorized, workers=args.workers, pass_day=args.pass_day,
        on_decision=None if args.json else _show)
    if args.json:
        print(json.dumps({
            "best": result.fitness, "initial_best": result.initial_fitness, "current": result.current_fitness, "stopped_by": result.stop_reason, "x": result.x.tolist(), "evaluations": result.evals,
            "seeded_points": result.warm_started,
            "decisions": [vars(d) for d in result.decisions]}, indent=2))
        return
    reason = {"improvement": f"it improved by {args.improvement:g}%", "budget": "all simulations are used",
              "target": "the target is reached"}[result.stop_reason]
    print(f"\nBest value {result.fitness:.6g}, from {result.initial_fitness:.6g} in the initial population")
    if result.current_fitness is not None:
        print(f"The current settings give {result.current_fitness:.6g}")
    print(f"Stopped after {result.evals} simulations because {reason}")
    print("x =", [float(f"{v:.6g}") for v in result.x])


def _previous(args: argparse.Namespace, dim: int) -> list[Previous] | None:
    if not args.previous and not args.previous_file:
        return None
    chosen: list[Previous] = [int(w) if w.isdigit() else w for w in args.previous or []]
    if args.previous_file:
        try:
            rows = np.loadtxt(args.previous_file, delimiter=",", ndmin=2)
        except (OSError, ValueError) as error:
            raise InvalidProblem(f"cannot read {args.previous_file}: {error}") from error
        values = rows[:, dim] if rows.shape[1] == dim + 1 else None
        chosen.append(Population(rows[:, :dim] if values is not None else rows, values, args.previous_file_day))
    return chosen


def _current(args: argparse.Namespace) -> Any:
    if args.current and args.current_file:
        raise InvalidProblem("give --current or --current-file, not both")
    if not args.current_file:
        return args.current
    try:
        return np.loadtxt(args.current_file, delimiter=",", ndmin=2)
    except (OSError, ValueError) as error:
        raise InvalidProblem(f"cannot read {args.current_file}: {error}") from error


def _show(decision: Decision) -> None:
    values = ", ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}" for k, v in decision.applied.items())
    print(f"[{decision.stage} at {decision.evals}] {decision.source}: {values or 'no change'}")
    print(f"    {decision.reason}")
    if decision.limited:
        print(f"    Moved into the allowed range: {', '.join(decision.limited)}")


def _objective(args: argparse.Namespace) -> tuple[Callable[..., Any], list[float], list[float], bool]:
    """A built-in test function, or `module:function` from the current folder."""
    if args.objective in FUNCTIONS:
        function, half = FUNCTIONS[args.objective]
        dim = args.dim or 10
        lower, upper = args.lower or [-half], args.upper or [half]
        vectorized = True
    else:
        module_name, _, attribute = args.objective.partition(":")
        if not attribute:
            raise InvalidProblem(f"{args.objective!r} is not one of {', '.join(FUNCTIONS)} or module:function")
        if os.getcwd() not in sys.path:
            sys.path.insert(0, os.getcwd())
        try:
            module = importlib.import_module(module_name)
            function = getattr(module, attribute)
        except (ImportError, AttributeError) as error:
            raise InvalidProblem(f"cannot load {args.objective}: {error}") from error
        lower = args.lower or list(getattr(module, "LOWER", []))
        upper = args.upper or list(getattr(module, "UPPER", []))
        if not lower or not upper:
            raise InvalidProblem("your own objective needs --lower and --upper, or LOWER and UPPER in its module")
        vectorized = args.vectorized
        dim = args.dim or max(len(lower), len(upper))
    return function, _repeat(lower, dim), _repeat(upper, dim), vectorized


def _repeat(values: list[float], dim: int) -> list[float]:
    if len(values) not in (1, dim):
        raise InvalidProblem(f"give one bound or {dim} bounds, not {len(values)}")
    return values * dim if len(values) == 1 else values


def _history(args: argparse.Namespace) -> None:
    if not os.path.exists(args.history):
        raise InvalidProblem(f"no history at {args.history}")
    for r in SqliteHistory(args.history).latest(args.limit):
        print(f"#{r.run_id} day {r.day} {r.problem} ({r.dim} variables): best {-r.best_fitness if r.maximize else r.best_fitness:.6g} after "
              f"{r.evals} evaluations, population {len(r.population)}, {r.warm_started} seeded, {r.status}")


def _bench(args: argparse.Namespace) -> None:
    unknown = set(args.functions) - set(FUNCTIONS)
    if unknown:
        raise InvalidProblem(f"unknown functions: {', '.join(sorted(unknown))}")
    print(run_benchmark(functions=args.functions, dim=args.dim, budget=args.budget, repeats=args.repeats,
                        advisor=args.advisor, model=args.model, base_url=args.base_url))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentic-jade", description=__doc__)
    commands = parser.add_subparsers(required=True)

    run = commands.add_parser("run", help="optimize an objective")
    run.add_argument("objective", help=f"module:function, or a test function: {', '.join(FUNCTIONS)}")
    run.add_argument("--lower", type=float, nargs="+", help="one value for all variables, or one each (default: LOWER and UPPER in your module)")
    run.add_argument("--upper", type=float, nargs="+")
    run.add_argument("--dim", type=int, help="number of variables")
    run.add_argument("--vectorized", action="store_true", help="the objective takes the whole population")
    run.add_argument("--workers", type=int, default=1, help="simulations to run at the same time")
    run.add_argument("--pass-day", action="store_true", help="call the objective with day=<the day>")
    run.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                     help="stop after this many simulations (default: %(default)s)")
    run.add_argument("--improvement", type=float, default=100 * DEFAULT_IMPROVEMENT, metavar="PERCENT",
                     help="stop once this much better than an initial population with previous points "
                          "(default: %(default)s, 0: never)")
    run.add_argument("--maximize", action="store_true", help="look for the largest value, not the smallest")
    run.add_argument("--name", help="problem name for the history (default: the objective)")
    run.add_argument("--family", default="", help="group of related problems that may learn from each other")
    run.add_argument("--description", default="", help="what the advisor should know about the problem")
    run.add_argument("--day", help="day the simulation stands for, YYYY-MM-DD (default: today)")
    run.add_argument("--current", type=float, nargs="+", help="what the plant runs with now, one value per variable")
    run.add_argument("--current-file", metavar="CSV", help="the same for several operating points, one per row")
    run.add_argument("--previous", nargs="+", metavar="WHICH",
                     help="use only these earlier populations: same-day, a day (YYYY-MM-DD) or a run number")
    run.add_argument("--previous-file", metavar="CSV",
                     help="use this population: one point per row, optionally followed by its value")
    run.add_argument("--previous-file-day", default="", help="day the population in the file comes from")
    run.add_argument("--advisor", choices=["claude", "llm", "rules", "plain"], default="claude")
    run.add_argument("--model", help="model name, needed for llm")
    run.add_argument("--base-url", help="address of an OpenAI-compatible API, for llm")
    run.add_argument("--reviews", type=int, default=4, help="advisor reviews during the run")
    run.add_argument("--target", type=float, help="stop once this value is reached")
    run.add_argument("--seed", type=int)
    run.add_argument("--history", default=DEFAULT_HISTORY, help="SQLite file with previous runs")
    run.add_argument("--no-history", action="store_true")
    run.add_argument("--json", action="store_true")
    run.set_defaults(command=_run)

    history = commands.add_parser("history", help="list previous runs")
    history.add_argument("--history", default=DEFAULT_HISTORY)
    history.add_argument("--limit", type=int, default=20)
    history.set_defaults(command=_history)

    bench = commands.add_parser("bench", help="compare an advisor with plain JADE")
    bench.add_argument("--functions", nargs="+", default=list(FUNCTIONS))
    bench.add_argument("--advisor", choices=["claude", "llm", "rules"], default="rules")
    bench.add_argument("--model")
    bench.add_argument("--base-url")
    bench.add_argument("--dim", type=int, default=10)
    bench.add_argument("--budget", type=int, default=10_000)
    bench.add_argument("--repeats", type=int, default=25)
    bench.set_defaults(command=_bench)
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
