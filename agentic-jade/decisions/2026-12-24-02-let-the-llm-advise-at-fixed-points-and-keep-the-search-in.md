# D-20261224-02: Let the LLM advise at fixed points and keep the search in code

- Date: 2026-12-24
- Status: proposed (2026-12-24)
- Decided by: proposed by Claude; owner Sasank has not reviewed it
- Related IDs: BR-ADV-001..004
- Supersedes: none

## Context
The user wants the LLM to decide the hyperparameters. JADE makes thousands of cheap steps, and a model call per generation would cost more than most objectives.

## Options considered
- Claude decides before the run and at a few reviews: few calls, every decision visible. Chosen.
- Claude decides every generation: slow and costly, and it would fight JADE's own adaptation of CR and F.
- Claude proposes candidate points itself: does not scale with the number of variables.

## Decision
One call plans the run and by default four calls review it. Code owns the search, the budget and the allowed ranges, and fixed rules take over when Claude cannot answer.

## Consequences
A run makes at most `reviews + 1` calls. Revisit if a benchmark with Claude shows that the reviews add nothing.
