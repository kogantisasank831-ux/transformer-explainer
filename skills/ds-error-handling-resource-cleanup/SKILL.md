---
name: ds-error-handling-resource-cleanup
description: Design or repair error propagation, recovery and resource ownership in backend and data science code. Use for API/worker exception mapping, partial acquisition, file/client/database/model lifetimes, cancellation, cleanup failures and retry ambiguity. Preserve accepted error and side-effect contracts; implement scoped fixes when requested. Do not substitute for general debugging, distributed recovery design, incident response or deployment.
---

# Error Handling and Resource Cleanup

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Do not infer business acceptance from existing code or from a proposed technical default.

## Define failure and ownership contracts

1. Trace acquisition, use, publication/commit and release for every owned resource. Separate caller-owned, shared/application-owned and operation-owned resources; do not close a supplied shared client merely because a helper used it. Include partially initialized resources, generators/streaming responses, subprocesses and supervised child work.
2. Classify expected invalid input/domain outcomes, authorization failures, retryable dependency failures, permanent failures, programming errors and cancellation. Map each to the accepted API/job/result contract, safe external detail and internal diagnostic context. Avoid broad catches that silently return empty data, zero predictions or success. Keep secrets and raw sensitive payloads out of exception messages, logs and chained trace output sent to users.
3. Specify cleanup behavior on success, acquisition failure, body failure, cancellation and release failure. Prefer native context managers, finally and an appropriate exit stack for variable/partial acquisition. Release in dependency-safe order, attempt remaining cleanup after a release fails, and define how primary and secondary errors stay observable without masking the primary failure. Log once at the owning boundary with safe context rather than repeatedly at every layer.
4. Read [failure-lifetime-checks.md](references/failure-lifetime-checks.md). Preserve supported-runtime cancellation and generator semantics; normally propagate cancellation after cleanup. Do not rely on garbage collection, destructors or interpreter shutdown for timely cleanup. Moving work to a thread does not make its effects cancellable or transactional.
5. Treat rollback, cleanup and business compensation separately. A network timeout may follow a committed write; retry only with an established safe/idempotent boundary and bounded budget. A close failure after successful publication must not imply no effect occurred. Keep poison-job, dead-letter, partial-result and fallback policies explicit instead of inventing them.
6. For an authorized fix, implement the smallest coherent lifetime/error change and exercise each relevant failure boundary with controlled injected faults. Assert returned error/code, primary cause, cleanup order/count, no later effect after failure and remaining ambiguous outcomes. Include cancellation for async owners and iteration/early-close paths for streams.

Use [failure-lifetime-record.md](assets/failure-lifetime-record.md) for a substantial change. Coordinate concurrency ownership with the concurrency skill when relevant; this workflow does not establish distributed exactly-once effects or authorize a new retry policy.

## Hand off

Assert observable behavior, boundaries and failure paths; preserve existing tests.

A written workflow or local pass does not establish remote CI success, operational readiness or deployment authorization.

Do not deploy, rotate real credentials, train/download models or provision infrastructure merely to apply this skill.

Record the result in [the record template](assets/failure-lifetime-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
