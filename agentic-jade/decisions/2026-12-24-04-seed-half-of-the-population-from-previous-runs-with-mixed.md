# D-20261224-04: Seed half of the population from previous runs with mixed spread

- Date: 2026-12-24
- Status: proposed (2026-12-24)
- Decided by: proposed by Claude; owner Sasank has not reviewed it
- Related IDs: BR-WARM-003
- Supersedes: none

## Context
Previous runs should shape the initial population, but the objective may have changed since.

## Options considered
- Tested shares 15, 30 and 50 percent, with a fixed spread of 5 percent of the range or a random one from 0.1 to 10 percent.
- Tested with the old optimum at the same place, near and far: 5 functions, 10 variables, 15 repeats.

## Decision
50 percent with the random spread. It did best when the old optimum was the same or near, and cost little when it was far. The other half stays random, and old values are always measured again.

## Consequences
Numbers: `docs/BENCHMARK.md`. Revisit for problems with many more variables or very small budgets.
