---
name: ds-test-fixtures-data
description: Create or repair reusable test fixtures, factories and datasets for backend and data science products. Use for deterministic synthetic records, tenant/state variants, temporary resources, setup/teardown, parallel isolation and leakage-safe evaluation fixtures. Preserve meaningful distributions and independent oracles with explicit provenance; protect secrets and production data. Do not treat fixture generation as a migration, model training, anonymization guarantee or approval to copy live records.
---

# Test Fixtures and Test Data

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep accepted intent, observations, hypotheses, proposed controls and unknowns distinct.

## Establish fixture contracts and provenance

1. Identify actual test consumers, accepted schemas/rules, necessary state combinations and supported runner. Separate minimal unit records, real integration resources, contract examples and evaluation datasets. Record source/license/permission and version where known; use synthetic or expressly approved data rather than copying live records into tests.
2. Define compact composable factories with valid defaults and explicit invalid/edge overrides. Make tenant/object relationships, cardinality, ordering, time units and expected outcomes deliberate. Avoid deriving all expected labels/results from the same production implementation under test. Synthetic data must still exercise realistic supported failure/shape conditions; random values alone do not provide coverage.
3. Read [fixture-data-checks.md](references/fixture-data-checks.md). Give mutable objects fresh ownership per test/generated example; select fixture scope by lifetime rather than convenience. Control time/randomness via injected seams and retain seed plus generator/version when used. Avoid global mutable state, surprising autouse side effects, test ordering and hidden network/model downloads.
4. For owned resources, register cleanup immediately after each successful acquisition and handle partial setup/failed assertions. Close clients/connections/tasks before removing only run-owned storage, use unique parallel namespaces and check teardown results. Borrowed/shared resources require a distinct owner. A yield fixture that fails before yield may not run its post-yield teardown; use appropriate finalizers/exit stacks.
5. For DS/ML, keep train/tuning/evaluation populations separated by the accepted entity/time/source policy, including duplicates and derived records. Record provenance, schema/features/labels and artifact IDs. Do not leak expected outcomes, future data or target-derived features into inputs. Keep actual model-quality datasets independent of tiny schema/unit fixtures; synthetic labels alone do not establish realistic model performance.
6. Implement the requested fixtures/data plus focused checks for valid defaults, intended invalid cases, independence, reproducibility, relationship/split constraints and relevant cleanup. Preserve deliberate edge values such as zero/False/empty rather than overwriting them through truthiness. Report coverage/provenance limits and do not claim anonymization or durable cleanup from an unchecked assumption.

Use [fixture-data-record.md](assets/fixture-data-record.md). Keep fixture-specific code in tests or existing test-support packages, adding dependencies only when useful. Do not create production test accounts, reset shared databases or alter accepted product rules in a fixture-only task.

## Hand off

Execute only checks within the requested scope and an appropriate authorized environment. Preserve normal runner failures, including collection/no-tests errors and missing or skipped required cases. Do not weaken assertions, baselines or targets to obtain green results. Assessment/modeling-only requests produce evidence and remedies rather than silently modifying code or running attacks.

Retain the release policy when evaluating or preparing a candidate: thorough relevant local checks, mandatory candidate-matched pytest unit and applicable integration/contract/regression CI gates for Python (native equivalents elsewhere), safe candidate/server smoke before promotion and basic post-deployment verification.

Report concrete outcomes, residual risk and scoped next work. Do not deploy, provision infrastructure, rotate real secrets, publish shared test/broker results or train/download models merely to apply this skill.

Record the result in [the record template](assets/fixture-data-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
