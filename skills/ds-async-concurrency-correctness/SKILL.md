---
name: ds-async-concurrency-correctness
description: Design, inspect and repair async, threaded, process or multi-worker code for backend and data science products. Use for races, bounded fan-out, cancellation, task/resource lifetime, shared state, worker duplication or concurrent model access. Verify invariants with controlled interleavings and supported runtime semantics. Do not treat process-local locks as distributed guarantees, concurrency checks as load testing, or this workflow as permission for live deployment.
---

# Async and Concurrency Correctness

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Use existing accepted contracts for small well-specified changes without demanding a new SRS.

## Define the concurrency contract

1. Identify the execution model and version: event loop/tasks, OS threads, processes, deployment replicas, queue delivery and database/object-store consistency. Map shared resources, owners, readers/writers, waits, effects and shutdown paths. Establish ordering, atomicity, isolation, duplicate handling, success/partial-failure and cancellation semantics from accepted rules.
2. Write the invariants and a concrete failing or risky interleaving. Mark cross-process/distributed guarantees separately from local coordination. Read [concurrency-checks.md](references/concurrency-checks.md); verify APIs and cancellation behavior in official documentation for the project's supported runtime, not simply the latest version.
3. Choose the narrowest applicable mechanism: ownership/immutability or message passing, bounded workers/queues, appropriate synchronization, transaction/unique constraint/compare-and-set, or lease with fencing where necessary. Protect the full invariant, not only one assignment. Keep network/model work outside critical sections when semantics allow. Define lock ordering and avoid holding scarce resources while waiting for work that needs them.
4. Bound queued work and active work separately. A semaphore around each of millions of pre-created tasks does not bound task memory. Account for per-process limits multiplied by replicas, downstream connections/rate limits, input/output buffering, executor queues and CPU/GPU model safety. Define overload/backpressure behavior from policy; do not invent dropping or partial-result semantics.
5. Give every task and resource a lifecycle owner. Await or explicitly supervise spawned tasks, observe errors and clean up on success/failure/cancellation. Use structured task lifetime where supported. Define deadline budgets, safe retries, sibling failure behavior and shutdown/drain policy. Cancellation of an await is not proof a thread, remote request or committed effect stopped; reconcile ambiguous outcomes before retrying.
6. For an authorized fix, implement the focused change and verify with deterministic synchronization/injected failures: contention, duplicate start, partial commit, cancellation while waiting/working, child failure and shutdown. Assert results, effect counts, bounded active/queued work and released resources. Avoid sleep-only race tests and flaky performance thresholds. Distinguish a deterministic reproduction from a proof over all schedules.

Use [concurrency-record.md](assets/concurrency-record.md) for invariants and evidence. Do not replace durable atomicity with an in-memory lock or claim exactly-once effects without specifying the transactional/idempotency boundary. If distributed policy or downstream semantics are unknown, scope the guarantee and keep affected release decisions open.

## Hand off

Use behavior-based cases and failure paths, not assertions that mirror private implementation.

Do not claim production readiness, performance or release approval from static inspection.

Record the result in [the record template](assets/concurrency-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
