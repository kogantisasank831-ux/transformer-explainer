# D-20261225-02: Let a first run use all its simulations

- Date: 2026-12-25
- Status: accepted
- Decided by: Sasank, 2026-12-25
- Related IDs: BR-STOP-004, Q-005, D-20261225-01
- Supersedes: none

## Context
With the 5% rule, a first run on the plant stopped after about 110 simulations and still made a loss.

## Options considered
- A run without a previous population ignores the 5% rule. Chosen.
- Keep the rule for every run: short first runs, and the result builds up over several days.

## Decision
The rule applies only when the initial population contains points of previous runs. This also covers a run where the advisor decides to reuse nothing.

## Consequences
A first run takes up to 5000 simulations. `budget` or `target` can shorten it.
