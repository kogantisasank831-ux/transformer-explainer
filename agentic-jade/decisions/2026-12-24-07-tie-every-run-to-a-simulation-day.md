# D-20261224-07: Tie every run to a simulation day

- Date: 2026-12-24
- Status: proposed
- Decided by: proposed by Claude; asked for by Sasank in general terms
- Related IDs: BR-WARM-001, BR-WARM-005, BR-HIST-001
- Supersedes: none

## Context
Sasank wants to provide the previous population, from another day or the same day, so that the optimizer knows how the simulation has been performing that day.

## Options considered
- Store the day with each run and let the caller choose days, runs or an own population. Chosen.
- Put the day into the problem name: needs no code, but the LLM could not relate days to each other.

## Decision
Every run has a day, today by default. `previous` limits what is reused to exactly what the caller names. Values are ranked only within one problem and one day, because the simulation can differ between days. The whole final population is stored instead of ten points.

## Consequences
A problem that does not depend on the day should still get a fixed `day`, so that all its runs can be ranked together. At least half of the new population stays random; whether the previous population may fill all of it is open (Q-003).
