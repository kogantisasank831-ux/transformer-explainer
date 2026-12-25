# D-20261225-03: Let any LLM be the advisor

- Date: 2026-12-25
- Status: accepted
- Decided by: Sasank, 2026-12-25 (any LLM); the way it is done is proposed
- Related IDs: BR-ADV-005, Q-002, D-20261224-03
- Supersedes: none

## Context
The first version could ask only Claude. The owner wants the optimizer to work with any LLM.

## Options considered
- One adapter for OpenAI-compatible chat APIs, plus a function of the caller for the rest. Chosen: many providers and local servers offer this API, and a function covers all others.
- One adapter per provider: more code and dependencies for the same result.
- A library that wraps all providers: a large dependency for two short requests.

## Decision
`advisor="llm"` takes a model name and a base URL. Prompt, limits and fallback are shared by all models. Claude stays the default and keeps its own adapter, because its API enforces the answer's schema.

## Consequences
Other models are asked for JSON in the prompt, so an answer can fail to fit; it is sent back once, then the rules decide. No model has been measured yet. Revisit the default once models have been compared.
