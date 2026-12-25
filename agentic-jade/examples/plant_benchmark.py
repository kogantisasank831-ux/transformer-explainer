"""What are previous populations worth on the plant? Takes a few minutes on 4 cores.

    python examples/plant_benchmark.py [repeats]
"""

import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import plant

from agentic_jade import optimize

BUDGET = 800
EARLIER = {"the same day": 0, "the day before": 1, "60 days before": 60}


def one_repeat(repeat: int) -> dict[str, tuple[float, float]]:
    today = date(2026, 1, 10) + timedelta(days=37 * repeat)

    with tempfile.TemporaryDirectory() as folder:
        def run(advisor, day, seed, budget=BUDGET, **options):
            return optimize(plant.cost, plant.LOWER, plant.UPPER, name="plant", budget=budget, improvement=None,
                            advisor=advisor,
                            day=day, seed=seed, pass_day=True, history=Path(folder) / f"{seed}.db", **options)

        def summary(result):
            return result.fitness, min(v for evals, v in result.trace if evals <= BUDGET // 4)

        results = {"plain JADE": summary(run("plain", today, 100 * repeat)),
                   "plain JADE, twice the evaluations": summary(run("plain", today, 100 * repeat + 2, 2 * BUDGET)),
                   "rules, no history": summary(run("rules", today, 100 * repeat + 1))}
        for label, distance in EARLIER.items():
            seed = 100 * repeat + 10 + distance
            earlier = today - timedelta(days=distance)
            run("plain", earlier, seed)
            results[f"rules, population of {label}"] = summary(run("rules", today, seed, previous=1))
        return results


def main() -> None:
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(one_repeat, range(repeats)))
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
