---
name: ds-transactions-consistency
description: Design, inspect, or repair transaction boundaries and consistency behavior for backend and data science products. Use for races, isolation anomalies, locking, optimistic concurrency, retries, idempotency, multi-resource workflows, outbox patterns, and read consistency. Ground guarantees in accepted invariants and actual engine semantics.
---

# Transactions and Consistency

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the invariant and boundary

1. Express each accepted invariant with the records/resources it spans, authorized writers, observation point, and failure behavior. Map current transaction boundaries, autocommit calls, connection/session ownership, ORM flush/commit behavior, constraints, locks, replicas, caches, messages, files, and external services. A function boundary is not necessarily a transaction boundary.
2. Read [the consistency checks](references/checks.md). Identify anomalies that can violate the invariant: lost update, write skew, duplicate creation, stale read, non-repeatable read, phantom, partial commit, retry duplication, out-of-order event, or replica lag. Match the isolation level and engine's actual semantics rather than relying on generic names.
3. Prefer database constraints and atomic statements for local invariants. Choose pessimistic locking, optimistic version checks, serializable transactions, advisory locks, or application coordination only with a named invariant and contention model. Define lock acquisition order, scope, timeout, deadlock handling, and resource lifetime. Process-local locks do not coordinate multiple workers or hosts.

## Make retry a whole-operation contract

Classify retryable engine errors by documented codes. On deadlock or serialization failure, roll back and retry the entire transaction from a clean session with bounded attempts, backoff, cancellation, and observability. Ensure inputs remain valid and external side effects are not duplicated. Do not retry arbitrary integrity, validation, or authorization failures.

Use idempotency keys and uniqueness at the authoritative boundary for client/job retries. Store outcome semantics and payload identity where required; a request identifier alone does not define equivalence. Keep network calls, model inference, file writes, and broker publication outside long-held database locks unless their failure contract is explicit.

## Coordinate multiple resources honestly

Do not claim atomicity across a database and external service without a supported distributed protocol. Use a transactional outbox/inbox, state machine, saga/compensation, or reconciliation according to accepted requirements. Define commit point, delivery semantics, deduplication identity, ordering, compensating limits, and human recovery. Compensating actions are new operations and may fail.

For DS workflows, preserve dataset/model/artifact identity with job state. Ensure concurrent training, evaluation, feature refresh, and registry promotion cannot publish mismatched artifacts or overwrite a newer result. Long computations should use claims/leases and short state transitions rather than holding database transactions open.

## Verify interleavings

Test controlled concurrent schedules, barriers, retries, duplicate requests, worker loss, stale versions, deadlocks, serialization failures, and partial external failures. Assert invariants from the authoritative store, not only response codes. Use the real supported engine for isolation claims; SQLite or mocks cannot establish PostgreSQL/MySQL/distributed behavior. Record isolation/session settings and connection-pool behavior used by the test.

## Hand off

This workflow does not itself authorize production migration, deployment, data repair, traffic replay, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
