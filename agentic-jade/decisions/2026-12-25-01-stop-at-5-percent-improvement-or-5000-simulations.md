# D-20261225-01: Stop at 5 percent improvement or 5000 simulations

- Date: 2026-12-25
- Status: accepted
- Decided by: Sasank, 2026-12-25
- Related IDs: BR-STOP-001..003, Q-005
- Supersedes: none

## Context
A run needs an end. The owner's rule: the objective is 5% better, up or down, than in the initial population, or around 5000 iterations have happened. One simulation is one iteration.

## Options considered
- The rule as given, for every run. Chosen.
- The rule only for runs that start from a previous population: raised as Q-005, because a first run starts from poor random points and reaches 5% almost at once.

## Decision
`improvement=0.05` and `budget=5000` are the defaults and both can be changed. The 5% is measured against the best value of the initial population, as a share of that value's size.

## Consequences
On the plant, a first run stopped after about 110 simulations while it still made a loss. Numbers: `docs/BENCHMARK.md`.
