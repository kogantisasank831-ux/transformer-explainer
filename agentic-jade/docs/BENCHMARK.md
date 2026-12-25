# Benchmark

Run on 2026-12-24, unless noted, with Python 3.13 and numpy 2.5. These are test functions, not real problems.

## The core against the paper

30 variables, population 100, mean error of 15 runs here and 50 in the paper (Table IV).

| Function, generations | Here, no archive | Paper | Here, archive | Paper |
|---|---|---|---|---|
| Sphere, 1500 | 7.9e-63 | 1.8e-60 | 1.7e-57 | 1.3e-54 |
| Rastrigin, 1000 | 1.1e-4 | 1.0e-4 | 1.5e-4 | 1.4e-4 |
| Ackley, 500 | 9.6e-10 | 8.2e-10 | 4.5e-9 | 3.0e-9 |
| Griewank, 500 | 9.0e-16 | 9.9e-8 | 9.0e-14 | 2.0e-4 |
| Rosenbrock, 3000 | 1.3e-30 | 8.0e-2 | 0 | 3.2e-1 |

Sphere, Rastrigin and Ackley agree. For Rosenbrock and Griewank the paper's mean and spread point to a few of its 50 runs
that got stuck; none of the 15 here did, so those two rows do not show a better implementation.

## Reusing previous runs, fixed rules, without an LLM

`agentic-jade bench`: 10 variables, 10,000 evaluations, 25 repeats. Every arm with history had three earlier runs of plain
JADE, whose 30,000 evaluations are not counted. "Near" moves the optimum by 1% of the range per variable, "far" by 40%.
The defaults were chosen with other random seeds on the same functions.

| Function | Arm | Median error at 10000 | Median error at 2000 | Beats plain at end |
|---|---|---|---|---|
| sphere | plain JADE | 2.69e-15 | 5.96e-01 |  |
| sphere | rules, no history | 2.69e-15 | 5.96e-01 | 0/25 |
| sphere | rules, history from the same optimum | 4.12e-15 | 4.12e-15 | 12/25 |
| sphere | rules, history from a near variant | 1.20e-16 | 6.29e-02 | 20/25 |
| sphere | rules, history from a far variant | 6.10e-15 | 7.53e-01 | 10/25 |
| rosenbrock | plain JADE | 9.03e-01 | 5.34e+01 |  |
| rosenbrock | rules, no history | 9.03e-01 | 5.34e+01 | 0/25 |
| rosenbrock | rules, history from the same optimum | 2.15e-05 | 1.21e+00 | 22/25 |
| rosenbrock | rules, history from a near variant | 6.46e-02 | 1.08e+01 | 18/25 |
| rosenbrock | rules, history from a far variant | 8.48e-01 | 7.78e+01 | 13/25 |
| rastrigin | plain JADE | 9.15e-05 | 2.70e+01 |  |
| rastrigin | rules, no history | 9.15e-05 | 2.70e+01 | 0/25 |
| rastrigin | rules, history from the same optimum | 4.48e-11 | 1.23e-04 | 25/25 |
| rastrigin | rules, history from a near variant | 2.65e-08 | 5.85e+00 | 25/25 |
| rastrigin | rules, history from a far variant | 1.40e-04 | 2.84e+01 | 10/25 |
| ackley | plain JADE | 4.52e-08 | 1.11e+00 |  |
| ackley | rules, no history | 4.52e-08 | 1.11e+00 | 0/25 |
| ackley | rules, history from the same optimum | 4.26e-08 | 4.26e-08 | 12/25 |
| ackley | rules, history from a near variant | 7.10e-09 | 1.71e-01 | 21/25 |
| ackley | rules, history from a far variant | 2.90e-08 | 1.41e+00 | 14/25 |
| griewank | plain JADE | 2.45e-02 | 8.54e-01 |  |
| griewank | rules, no history | 2.45e-02 | 8.54e-01 | 0/25 |
| griewank | rules, history from the same optimum | 4.31e-03 | 2.97e-02 | 21/25 |
| griewank | rules, history from a near variant | 2.34e-02 | 7.07e-01 | 11/25 |
| griewank | rules, history from a far variant | 2.68e-02 | 8.41e-01 | 12/25 |

What this shows:

- Same optimum: at a fifth of the budget the error is far lower on every function.
- Near variant: better early on every function; at the end clearly better on four, no difference on Griewank.
- Far variant: roughly the same as plain JADE, so an outdated history does little harm.
- Without history the rules equal plain JADE here, because the paper's settings fit this budget.

## The plant

`python examples/plant_benchmark.py --repeats 24`, run on 2026-12-25: 12 settings, 800 simulations per run, 24 different days, fixed
rules, 19 minutes on 4 cores. About 90% of random settings cannot be simulated because a bed runs away. Profit per hour, higher is
better. Raw losses per day: [results/plant_24_days.json](results/plant_24_days.json).

| Arm | Median profit per hour after 200 | at the end | Worst | Beats plain JADE |
|---|---|---|---|---|
| plain JADE | 253 | 946 | 194 |  |
| plain JADE, twice the evaluations | 496 | 1315 | 408 | 23/24 |
| rules, no history | 368 | 1375 | 318 | 20/24 |
| rules, no history, twice the evaluations | 325 | 1772 | 529 | 24/24 |
| rules, population of the same day | 1221 | 1552 | 526 | 24/24 |
| rules, population of the day before | 1250 | 1653 | 470 | 24/24 |
| rules, population of 60 days before | 1060 | 1781 | 539 | 24/24 |

`python docs/results/analyze_plant.py` compares the arms day by day (median difference, 95% bootstrap interval, Wilcoxon test):

- **An earlier population makes a run of 800 better than a fresh one:** day before +248 (34 to 723), better on 20 of 24 days, p = 0.0002.
- **It does not beat spending the earlier run's simulations today:** against a fresh run of 1600 the day before gives +18 (-91 to 81),
  13 of 24 days, p = 0.92. So history helps when the earlier run was needed anyway, not as a reason to make one.
- An earlier version of this page compared only with plain JADE at 1600 simulations and credited the whole gain to the earlier
  population. Most of that gain comes from the rules' smaller population (10 or 16 instead of 37), which suits a small budget.
- No run converged: results still differ a lot from run to run, so more simulations would help.
- An earlier day's best settings can be unusable today, for example when the catalyst is fresher. They are always simulated again.

`--advisor claude`, or `--advisor llm --model NAME --base-url URL`, adds the same arms with that model as the advisor (about 15 calls per day, 360
for 24 days). It has not been run yet.

## The stop rule on the plant

A run stops at 5% better than its initial population or at 5000 simulations, and starts from the day before. A first run has no day
before and uses all 5000 (BR-STOP-004). Four series that begin on different dates, fixed rules:

| Series | Day 1, all 5000 | Day 2, initial population | Day 2, end | Day 2, simulations |
|---|---|---|---|---|
| 1 | 653 | 571 | 579 | 5000 |
| 2 | 2641 | 2688 | 2830 | 814 |
| 3 | 1591 | 1595 | 1634 | 5000 |
| 4 | 2876 | 2815 | 2891 | 5000 |

Day 2 often used all 5000 as well, because little was left to gain near the solution of day 1. Series 1 got stuck at a poor solution, and
starting from it did not help on day 2 either. `python examples/plant_daily.py` repeats this with 8 series and more days, and can take an
hour.

This is why a first run ignores the 5%. Before that decision it stopped there too (medians of 8 series):

| Day | Profit in the initial population | Profit at the end | Simulations | Runs that used all 5000 |
|---|---|---|---|---|
| 1 | -552 | -126 | 111 | 0/8 |
| 2 | -22 | 306 | 74 | 0/8 |
| 3 | 364 | 481 | 74 | 0/8 |
| 4 | 494 | 586 | 148 | 0/8 |
| 5 | 737 | 869 | 92 | 0/8 |
| 6 | 983 | 1104 | 148 | 0/8 |
| 7 | 1206 | 1288 | 185 | 0/8 |
| 8 | 1306 | 1450 | 388 | 0/8 |

The first run stopped while it still made a loss, because random settings are easy to beat by 5%. The profit then built up over days.

Not measured: a language model as the advisor, and any real simulator.
