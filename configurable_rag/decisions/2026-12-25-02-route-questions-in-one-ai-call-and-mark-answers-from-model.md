# D-20261225-02: Route questions in one AI call and mark answers from model knowledge

- Date: 2026-12-25
- Status: proposed
- Decided by: Sasank (owner) asked for an optional planner with its own model and routes such as SQL only and model knowledge; the details are Claude's design
- Related IDs: RAG-049, RAG-050, RAG-051, RAG-052, RAG-053
- Supersedes: none

## Context
Questions differ: the status of an RFQ needs one query, "what is a PO" needs no source, and a comparison needs a plan.
Before, every question took the same path, and the planner could not have its own model in `config`.

## Options considered
- A classifier first and the existing choice of queries after it: simpler parts, but one more AI call for each status question.
- One call that picks the route and its queries: chosen. The planner stays a separate step, for routes with `plan`.

## Decision
Routes are defined by the user in `config/routes.yaml`, with four to start from. A question without a usable route may use
every source. Answers from the model's knowledge have `basis: model_knowledge` and a note, and the model can hand a question
back to the sources. Access checks and question guardrails run before the router.

## Consequences
The AI can pick a wrong route; descriptions and examples are the way to improve it. Answers from the model's knowledge cannot
be checked against sources. The planner still decides all steps at once.
