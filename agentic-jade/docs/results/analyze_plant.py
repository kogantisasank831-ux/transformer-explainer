"""Paired comparison of the arms of plant_benchmark.py, day by day. Needs scipy.

    python docs/results/analyze_plant.py [results.json]
"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

PAIRS = [
    ("{a}, no history", "plain JADE"),
    ("{a}, no history, twice the evaluations", "plain JADE, twice the evaluations"),
    ("{a}, population of the same day", "{a}, no history"),
    ("{a}, population of the day before", "{a}, no history"),
    ("{a}, population of 60 days before", "{a}, no history"),
    ("{a}, population of the same day", "{a}, no history, twice the evaluations"),
    ("{a}, population of the day before", "{a}, no history, twice the evaluations"),
    ("{a}, population of 60 days before", "{a}, no history, twice the evaluations"),
    ("{m}, no history", "rules, no history"),
    ("{m}, no history, twice the evaluations", "rules, no history, twice the evaluations"),
    ("{m}, population of the day before", "rules, population of the day before"),
]


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("plant_24_days.json")
    days = json.loads(path.read_text())
    profit = {arm: -np.array([day[arm][0] for day in days]) for arm in days[0]}
    print("| Arm | Lower quartile | Median | Upper quartile |\n|---|---|---|---|")
    for arm, values in profit.items():
        print(f"| {arm} | " + " | ".join(f"{q:.0f}" for q in np.percentile(values, [25, 50, 75])) + " |")

    rng = np.random.default_rng(0)
    print("\n| Arm | Against | Median difference | 95% interval | Better on | Wilcoxon p |\n|---|---|---|---|---|---|")
    done = set()
    for name in ("rules", "claude", "llm"):
        for pair in PAIRS:
            arm, other = (label.format(a=name, m=name) for label in pair)
            if arm == other or (arm, other) in done or arm not in profit or other not in profit:
                continue
            done.add((arm, other))
            difference = profit[arm] - profit[other]
            resampled = np.median(difference[rng.integers(0, len(difference), (10000, len(difference)))], axis=1)
            low, high = np.percentile(resampled, [2.5, 97.5])
            print(f"| {arm} | {other} | {np.median(difference):.0f} | {low:.0f} to {high:.0f} |"
                  f" {(difference > 0).sum()}/{len(difference)} | {wilcoxon(difference).pvalue:.4f} |")


if __name__ == "__main__":
    main()
