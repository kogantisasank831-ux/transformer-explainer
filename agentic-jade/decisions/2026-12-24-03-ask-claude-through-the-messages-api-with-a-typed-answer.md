# D-20261224-03: Ask Claude through the Messages API with a typed answer

- Date: 2026-12-24
- Status: proposed (2026-12-24)
- Decided by: proposed by Claude; owner Sasank has not reviewed it
- Related IDs: BR-ADV-003
- Supersedes: none

## Context
The advisor needs a small set of numbers, not a conversation or tools.

## Options considered
- Messages API with a typed answer: one request per decision, checked against a schema. Chosen.
- Hosted agent with tools: more moving parts, and the sequence of steps is already fixed in code.

## Decision
`ClaudeAdvisor` uses the `anthropic` SDK with model `claude-opus-5-6` at medium effort; both can be changed. A refusal goes to the rules like any other failure, so no second model is configured. Another provider only has to implement the `Advisor` protocol.

## Consequences
Claude Opus 5.6 needs 30-day data retention; an organization with zero retention must pass another model.
