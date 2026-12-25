# D-20261225-04: Start generation 0 from the plant's current settings

- Date: 2026-12-25
- Status: accepted
- Decided by: Sasank, 2026-12-25 (current settings and recent runs form generation 0); the details are proposed
- Related IDs: BR-WARM-006, BR-STOP-004
- Supersedes: none

## Context
The initial population should be what the plant may be running with at the moment, together with the populations and results of recent runs. Until now only stored or provided earlier populations could enter.

## Options considered
- Results of earlier days: simulate their points again. Chosen: the plant changes from day to day, so an old result can be wrong today. The old results still rank the points and inform the LLM.
- Use the old results as they are: saves up to half a population of simulations, but one outdated value that is too good would steer the whole run.
- 5% rule when only current settings are given: it stays off, as in any first run. Chosen: on the plant it ended a run after 20 simulations at a profit of 180, while 800 simulations reached 1,213 (one seed).

## Decision
`current` takes one or more operating points. They always enter generation 0 first, up to half of the population. Points of recent runs, newest day first, fill the rest of the reused share, then points close to both. The other half stays random.

## Consequences
The result reports what the current settings are worth in the simulation. Its benefit has not been benchmarked. Revisit if simulating old points again costs too much.
