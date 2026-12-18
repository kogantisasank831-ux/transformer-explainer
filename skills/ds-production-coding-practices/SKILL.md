---
name: ds-production-coding-practices
description: Implement scoped backend and data science features from accepted project logic and contracts using maintainable, typed, secure and testable production code. Use when writing or hardening APIs, services, workers, data transformations or inference boundaries. Preserve native project standards and add DS checks only where relevant. Do not substitute this workflow for requirements discovery, a full security audit, model evaluation or deployment.
---

# Production Coding Practices

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Before resuming, verify the recorded branch, commit, dirty files and external environment; stale progress is evidence to reconcile, not authority.

Use existing accepted contracts for small well-specified changes without demanding a new SRS.

For a new product, consequential feature or other scope governed by the end-to-end lifecycle, require `G1_SRS_LOGIC`, `G2_ARCHITECTURE_CONTRACTS` and `G3_PLAN_TEST_STRATEGY` in the project-logic gate table. Each must be `PASS` or `CONDITIONAL` with the exact affected slice listed. A missing, `BLOCKED` or `NOT_APPLICABLE` prerequisite blocks domain behavior. Continue documentation, investigation, neutral scaffolding and unrelated permitted slices. For an urgent repair, record its accepted behavior, bounded authority and gate evidence rather than silently bypassing the baseline.

## Implement a bounded vertical change

1. Map the requested behavior to rules, inputs, outputs, side effects and failure cases. Inspect all affected callers, persistence and public contracts. Identify relevant checks before editing. Keep unrelated cleanup outside the change.
2. Choose the simplest design consistent with those rules. Separate transport/schema handling, domain decisions and persistence/external effects where useful; reuse established boundaries rather than introducing layers for their own sake. Prefer explicit dependencies over import-time clients, global mutable state or hidden notebook execution order.
3. Implement working behavior end to end. Use descriptive names, small cohesive units, typed public boundaries and appropriate external-schema validation. Use Pydantic when it fits existing Python conventions, not as a compulsory dependency. Keep coercion, numeric precision, time zones, ordering, null/missing and compatibility semantics aligned with the contract.
4. Enforce authentication/authorization and tenant scope at trusted boundaries and on object access. Parameterize database operations. Validate paths/payload sizes and redact secrets or sensitive records from logs. Model/LLM output never grants permission or becomes trusted executable instructions.
5. Make effects deliberate: transaction boundary, duplicate handling, bounded retries only for safe operations, timeouts, cancellation, resource ownership and cleanup. Return explicit expected errors, preserve diagnostic causes internally, and avoid silent fallback that changes business meaning. Do not add unbounded fan-out or hide blocking work in async handlers.
6. Apply the relevant profile in [implementation-checks.md](references/implementation-checks.md). Add meaningful cases for new consequential behavior and existing regression risks. Preserve existing tests and the package's supported runtime. A placeholder endpoint or fabricated model result is not a completed feature.

Use [implementation-record.md](assets/implementation-record.md) for a substantial coding handoff. Keep minor fixes concise. Maintain `WORK_PROGRESS.md` at meaningful checkpoints and before a context limit or workday ends: record current files/symbols, database/config state, discoveries, actual commands/results, blockers and one exact next action. Transfer stable accepted process or input/output facts promptly into `PROJECT_LOGIC.md`; observed code or database behavior remains observed until reconciled. Defer consequential missing business rules through the project question/decision ledger while implementing independent accepted behavior.

## Hand off

Use behavior-based cases and failure paths, not assertions that mirror private implementation.

After thorough relevant local checks, record `G4_IMPLEMENT_LOCAL` for the exact slice and code revision, with actual results, failures/skips, code-review status and remaining applicable gates.

At closeout, update `PROJECT_LOGIC.md` with implementation status, actual process and input/output contracts, code/test links, verification state and a future change-impact note naming dependencies that require re-review. For parked work, record the reason, owner and restart condition there. Then remove completed/parked detail from `WORK_PROGRESS.md` and set it to `no_active_work` or the next active item. Do not claim production readiness, performance or release approval from static inspection.

Record the result in [the record template](assets/implementation-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
