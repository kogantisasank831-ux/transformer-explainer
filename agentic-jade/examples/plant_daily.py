"""Follow the plant for some days with the default stop rule (5% better or 5000 simulations; the first day uses all 5000).

Takes up to an hour on 4 cores.

    python examples/plant_daily.py [days, default 2]
"""

import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import plant

from agentic_jade import optimize


def follow(chain: int, days: int) -> list[tuple[int, float, float, int]]:
    """(day, profit in the initial population, profit at the end, simulations) with the day before as the start."""
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for n in range(days):
            day = date(2026, 1, 10) + timedelta(days=60 * chain + n)
            result = optimize(plant.cost, plant.LOWER, plant.UPPER, name="plant", advisor="rules", pass_day=True,
                              day=day, previous=day - timedelta(days=1) if n else None,
                              history=Path(folder) / "h.db", seed=100 * chain + n)
            rows.append((n + 1, -result.initial_fitness, -result.fitness, result.evals))
    return rows


def main() -> None:
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    with ProcessPoolExecutor() as pool:
        chains = np.array(list(pool.map(follow, range(8), [days] * 8)))
    print("| Day | Profit in the initial population | Profit at the end | Simulations | Runs that used all 5000 |")
    print("|---|---|---|---|---|")
    for n in range(days):
        _, start, end, used = np.median(chains[:, n], axis=0)
        print(f"| {n + 1} | {start:.0f} | {end:.0f} | {used:.0f} | {(chains[:, n, 3] >= 5000).sum()}/8 |")


if __name__ == "__main__":
    main()
