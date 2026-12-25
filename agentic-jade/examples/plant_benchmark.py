"""What are previous populations worth on the plant? Takes a few minutes on 4 cores.

    python examples/plant_benchmark.py --repeats 24 --out results.json
    python examples/plant_benchmark.py --repeats 24 --out claude.json --advisor claude
    python examples/plant_benchmark.py --repeats 24 --out llm.json --advisor llm --model NAME --base-url URL

With --advisor, a language model sets the hyperparameters in three more arms, each beside the same arm with the rules. That is
15 calls for each repeat. The comparison ends when the model does not answer, so that rules never pass for it.
"""

import argparse
import json
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from functools import partial
from pathlib import Path

import numpy as np
import plant

from agentic_jade import optimize

BUDGET = 800
EARLIER = {"the same day": 0, "the day before": 1, "60 days before": 60}
DESCRIPTION = ("Loss per hour of a simulated chemical plant with three cooled reactor beds and a recycle stream. "
               "Many settings make a bed run away; those simulations fail. Conditions change a little every day.")


def one_repeat(repeat: int, source: str | None = None, **llm: str | None) -> dict[str, tuple[float, float]]:
    today = date(2026, 1, 10) + timedelta(days=37 * repeat)

    with tempfile.TemporaryDirectory() as folder:
        def run(advisor, day, seed, budget=BUDGET, **options):
            options.setdefault("history", Path(folder) / f"{seed}.db")
            result = optimize(plant.cost, plant.LOWER, plant.UPPER, name="plant", description=DESCRIPTION,
                              budget=budget, improvement=None, advisor=advisor, day=day, seed=seed, pass_day=True,
                              **options)
            if failed := [d.source for d in result.decisions if "failed" in d.source]:
                raise SystemExit(f"stopped: {failed[0]}")
            return result

        def summary(result):
            return result.fitness, min(v for evals, v in result.trace if evals <= BUDGET // 4)

        results = {"plain JADE": summary(run("plain", today, 100 * repeat)),
                   "plain JADE, twice the evaluations": summary(run("plain", today, 100 * repeat + 2, 2 * BUDGET)),
                   "rules, no history": summary(run("rules", today, 100 * repeat + 1)),
                   "rules, no history, twice the evaluations":
                       summary(run("rules", today, 100 * repeat + 3, 2 * BUDGET))}
        for label, distance in EARLIER.items():
            seed = 100 * repeat + 10 + distance
            earlier = today - timedelta(days=distance)
            run("plain", earlier, seed)
            results[f"rules, population of {label}"] = summary(run("rules", today, seed, previous=1))
            if source and distance == 1:
                results[f"{source}, population of {label}"] = summary(run(source, today, seed, previous=1, **llm))
        if source:
            results[f"{source}, no history"] = summary(run(source, today, 100 * repeat + 1, history=None, **llm))
            results[f"{source}, no history, twice the evaluations"] = summary(
                run(source, today, 100 * repeat + 3, 2 * BUDGET, history=None, **llm))
        return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=8)
    parser.add_argument("--out", type=Path, help="file for the raw results")
    parser.add_argument("--advisor", choices=["claude", "llm"], help="add the arms in which this model decides")
    parser.add_argument("--model")
    parser.add_argument("--base-url")
    args = parser.parse_args()
    repeats = args.repeats
    job = partial(one_repeat, source=args.advisor, model=args.model, base_url=args.base_url)
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(job, range(repeats)))
    if args.out:
        args.out.write_text(json.dumps(results, indent=1))
    print(f"| Arm | Median profit per hour after {BUDGET // 4} | at the end | Worst | Beats plain JADE |")
    print("|---|---|---|---|---|")
    for arm in results[0]:
        final = -np.array([r[arm][0] for r in results])
        early = -np.array([r[arm][1] for r in results])
        plain = -np.array([r["plain JADE"][0] for r in results])
        wins = "" if arm == "plain JADE" else f"{(final > plain).sum()}/{repeats}"
        print(f"| {arm} | {np.median(early):.0f} | {np.median(final):.0f} | {final.min():.0f} | {wins} |")


if __name__ == "__main__":
    main()
