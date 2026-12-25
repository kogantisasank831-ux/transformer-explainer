# D-20261225-03: Plan linked lookups in steps with the results so far

- Date: 2026-12-25
- Status: accepted
- Decided by: Sasank (owner) asked to continue with step-by-step lookup, optional and with a limit; the details are Claude's design
- Related IDs: RAG-054, RAG-055
- Supersedes: none

## Context
"What warranty applies to the product in RFQ-118?" needs the product from SQL before the documents can be searched.
The planner wrote all lookups before it knew any result.

## Options considered
- An agent that freely calls tools: flexible, but hard to limit, audit and resume.
- Planning in rounds, with the evidence so far as input: chosen. It reuses the existing checks, limits and saved steps.

## Decision
After each round the planner sees the redacted evidence and plans the next lookups or none. Off by default, 3 rounds unless
the user sets another limit. Records named in a later lookup are checked again, and refused lookups are left out.

## Consequences
Each further round costs a planner call, also the one that finds nothing missing. How well a real model links lookups is not
verified.
