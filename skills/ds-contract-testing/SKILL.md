---
name: ds-contract-testing
description: Implement or evaluate executable contract tests for backend and data science APIs, events, jobs, files, inference and tool interfaces. Use for consumer/provider expectations, schema/error/version changes and rolling compatibility. Exercise actual consumer code and provider behavior against independent accepted contracts, record tested version pairs and distinguish schema checks from behavioral verification. Do not replace API design, full integration/end-to-end testing, model evaluation or deployment.
---

# Contract Testing

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Define the observable oracle independently of the implementation. Keep accepted intent, observed legacy behavior and unresolved decisions distinct. Do not freeze a known defect as correct behavior, invent missing policy/quality thresholds or weaken an assertion to match current output.

## Identify the compatibility contract

1. Read the accepted interface source/revision and identify producer/provider, consumers, transport/serialization and deployed/supported versions. Map required and optional fields, types, errors/statuses, auth context, default/unknown behavior, ordering and evolution rules. Keep unresolved product policy explicit; contract tests enforce accepted expectations rather than inventing them.
2. Choose a proportionate method: executable accepted examples and schema checks, consumer-driven contracts with provider verification, or the repository's established tooling. Don't add a broker/framework for a small local boundary without need. Schema validity, consumer parsing, provider conformance and supported version-pair compatibility are separate claims.
3. Exercise actual consumer request construction/parsing and its error handling against independent fixtures or a contract-governed fake provider. A test that only calls a mock and never the consumer proves little. Use minimal constrained matchers: loosen irrelevant volatile IDs/timestamps while retaining meaningful types, formats, enums, nullability, required fields and semantics.
4. Read [contract-verification-checks.md](references/contract-verification-checks.md). Verify actual provider responses/events under controlled provider states against the same accepted expectations. Keep provider state setup isolated and avoid deriving both the schema and expected data solely from the changed producer. If provider verification cannot run, leave it unverified; consumer success alone cannot establish the provider honored the contract.
5. Test consequential compatibility pairs and breaking mutations: current/new provider with supported old/new consumers, additive optional fields versus removals/type changes, error/status evolution, pending/completed job variants and event/file/model schema versions. Do not assert unsupported backward compatibility by testing only two functions changed together.
6. Run the focused suite and record exact consumer/provider/contract/config/artifact versions and results. Bind any compatibility gate to the candidate and actually supported counterpart versions; a stale published pact or generated OpenAPI diff is not current provider evidence. Preserve normal failures for violated accepted contracts; report the discrepancy without altering production code in a tests-only task.

Use [contract-test-record.md](assets/contract-test-record.md) for the matrix and evidence. Contract success establishes the checked interaction only; it does not prove database persistence, actual authorization enforcement, full workflow recovery or statistical inference quality.

## Hand off

Inspect collection and run the smallest meaningful requested suite plus affected checks. Record the exact command, environment, candidate/source and relevant config/data/model identities, counts, failures, skips and artifacts. Preserve runner exit codes: no collected tests, missing required dependencies, collection errors, timeouts and skipped required cases are not passes. Use only defined paths/profiles and registered markers.

Keep a tests-only request scoped to tests and necessary test configuration/fixtures. Report discovered defects with reproducing cases; do not silently fix production code, alter public contracts or deploy. If fixes are also requested, implement them separately and retain before/after evidence where feasible. Finish with concrete findings/results and limits rather than a blanket correctness, security, quality or readiness claim.

Record the result in [the record template](assets/contract-test-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
