# D-20261224-05: Do not reuse learned CR and F by default

- Date: 2026-12-24
- Status: proposed (2026-12-24)
- Decided by: proposed by Claude; owner Sasank has not reviewed it
- Related IDs: BR-ADV-004
- Supersedes: none

## Context
Each run stores the mean CR and F that JADE settled on. Starting the next run from them looked natural.

## Options considered
- Reuse them: helped on Rastrigin and Rosenbrock, slowed Sphere and Ackley, and hurt early progress when the optimum had moved far.
- Start at 0.5 as in the paper: JADE finds good values itself within a few generations. Chosen.

## Decision
The rules start at 0.5. Claude sees the stored means and may use them.

## Consequences
Revisit with results from real problems.
