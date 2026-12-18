# Backend and Data Science Architecture Review mode

Part of [ds-system-architecture](../SKILL.md). Record with [the review record](../assets/review-record.md).

## Review critical scenarios

Read [review-scenarios.md](review-checks.md). Trace important success and failure paths through identity, validation, state ownership, contracts, transactions/dispatch, dependencies and user-visible outcomes.

- Check each accepted rule and relevant NFR against a concrete mechanism and planned/actual verification. Identify contradictions and insufficiently specified conditions without inventing targets.
- Inspect trust/tenant boundaries, authoritative state, duplicate/concurrent requests, order/replay, timeout, cancellation, overload, partial failure, unknown outcomes and recovery where applicable.
- Examine deployment/resource isolation, migration/coexistence, rollback limits, secrets/configuration, observability and operational ownership. A diagram or backup schedule is not evidence of runtime recovery.
- For ML, inspect time/label/feature availability, split/preprocessing boundaries, evaluation validity, artifact/inference parity, lineage, quality drift and rollback. Mark model concerns not applicable for ordinary backends.
- For RAG/agents, trace retrieval/cache/checkpoint permissions, untrusted content, evidence version/deletion, tool authority, bounded execution and partial effects. Prompts cannot establish authorization.
- Check mandatory local/CI/server test stages: relevant deep local checks, pytest/required CI evidence for Python candidates, safe candidate smoke before promotion and post-rollout verification. Distinguish design of a gate from demonstrated enforcement.

## Ground findings and alternatives

- Classify evidence as observed design/code, executed verification, justified hypothesis or unknown/not assessed. Use file/symbol or document-section references and describe missing evidence; a document claim is not a measured fact.
- Give stable finding IDs, affected rule/component, severity, confidence, consequence/preconditions, proposed action, validation and scoped blocking activity. Do not conflate severity with confidence or make every unknown a critical flaw.
- Preserve existing strengths and sound tradeoffs. Group symptoms by cause; recommend the smallest remedy supported by the risk. Compare alternatives for consequential changes, including operating cost and migration, rather than rewriting the whole system.
- Do not call authorization absent without examining relevant shared layers, promise exactly-once external effects from a queue/transaction alone, infer capacity from users, sum component percentiles, or claim measured model-quality loss from leakage without evidence.
- Check current primary documentation when version-specific features, advisories or formal obligations determine a conclusion. Do not claim blanket compliance or universal production readiness.

## Deliver the review

Use [architecture-review.md](../assets/review-record.md), scaling detail to risk. State reviewed sources, coverage, strengths, findings, dependency-ordered actions and unanswered decisions. A focused review can conclude that no blocking issue was found within scope while retaining explicit limits.

- State suitability for the named next activity: supported by current evidence, conditionally supported with exact dependencies, or blocked. A release decision still needs candidate-specific readiness evidence.
- When documentation updates are requested, record observed discrepancies and review decisions in the authoritative design/logic/ADRs without silently changing accepted business rules or marking suggestions accepted.
- Hand design/planning/coding the relevant revisions, finding/rule IDs, remedy options and required proof. Verify specialist skill availability before invoking it. Do not implement fixes, run intrusive tests, spend resources or deploy unless separately requested.
