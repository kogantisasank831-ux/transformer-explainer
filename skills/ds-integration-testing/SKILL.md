---
name: ds-integration-testing
description: Create and execute scoped integration tests for backend and data science components against real supported dependencies in isolated environments. Use for database transactions/migrations, queues/workers, caches, files/object stores, external adapters or inference runtime wiring. Identify real versus simulated boundaries, verify failures and cleanup, and preserve required CI gating. Do not call mocked unit tests integration proof, substitute a different database for target semantics, or run destructive tests on live systems.
---

# Integration Testing

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Define the observable oracle independently of the implementation. Keep accepted intent, observed legacy behavior and unresolved decisions distinct. Do not freeze a known defect as correct behavior, invent missing policy/quality thresholds or weaken an assertion to match current output.

## Establish the actual integration surface

1. Map the collaborating production modules and dependency contracts to test. Identify the real target engine/service/version, schema/migration, config and driver/runtime. Select representative success and failure scenarios from accepted rules, including authorization scope, persistence/effect invariants and retries where relevant.
2. Confirm a disposable authorized test environment and scoped credentials/resources before writes. Use dedicated databases/namespaces/buckets/queues or temporary local paths, unique per run/parallel worker. Check target identity explicitly; never infer a destructive reset is safe from an environment variable named test. If the required service is unavailable, report a blocked required suite rather than silently falling back to a fake or skipping green.
3. Reuse supported test infrastructure and native dependency tooling. Apply actual migrations when migration behavior is in scope and exercise the real adapter/code path. Don't replace PostgreSQL/MariaDB with SQLite to claim their transaction, SQL or locking semantics. Local emulators/sandboxes establish only their documented boundary; name differences from the deployment target.
4. Read [integration-checks.md](references/integration-checks.md). Arrange independent fixtures and verify state through a real read/connection after the expected commit. Assert rollback/atomicity, uniqueness/tenant constraints, serialization, duplicate delivery, failure propagation and resource cleanup as implicated. Coordinate concurrent operations with deterministic events/barriers and bounded waits rather than sleep-only races.
5. Register cleanup immediately after resource creation and handle partial setup, failed assertions and child-process shutdown. Rollback-only fixtures cannot prove commit behavior across sessions and may not isolate workers using separate connections. Teardown only resources owned by the run; retain redacted failure diagnostics and report cleanup failure.
6. Execute the focused suite with explicit membership/environment and preserve result status. Keep any simulated remote provider or model visible in evidence. Do not add paid calls, large downloads, infrastructure provisioning or production fault injection as routine integration setup; describe required unavailable boundaries and the next authorized verification task.

Use [integration-test-record.md](assets/integration-test-record.md) for boundary and environment evidence. A passing real storage test does not by itself verify an entire user journey, deployed connectivity, consumer-version compatibility or model quality.

## Hand off

Inspect collection and run the smallest meaningful requested suite plus affected checks. Record the exact command, environment, candidate/source and relevant config/data/model identities, counts, failures, skips and artifacts. Preserve runner exit codes: no collected tests, missing required dependencies, collection errors, timeouts and skipped required cases are not passes. Use only defined paths/profiles and registered markers.

Keep a tests-only request scoped to tests and necessary test configuration/fixtures. Report discovered defects with reproducing cases; do not silently fix production code, alter public contracts or deploy. If fixes are also requested, implement them separately and retain before/after evidence where feasible. Finish with concrete findings/results and limits rather than a blanket correctness, security, quality or readiness claim.

Record the result in [the record template](assets/integration-test-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
