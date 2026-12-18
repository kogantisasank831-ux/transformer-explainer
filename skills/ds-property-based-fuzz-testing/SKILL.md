---
name: ds-property-based-fuzz-testing
description: Create and run bounded property-based, stateful or fuzz tests for backend and data science code from accepted invariants. Use for parsers, serializers, transformations, numerical/validation edges, protocol inputs and state transitions where examples alone leave gaps. Generate structured valid and invalid domains, retain minimized reproducers and distinguish tested exploration from proof or a security audit. Keep tests-only scope and never fuzz live services without explicit scope.
---

# Property-Based and Fuzz Testing

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep accepted intent, observations, hypotheses, proposed controls and unknowns distinct.

## Define a meaningful generated experiment

1. Select the stable target and accepted properties: independent invariants, metamorphic relations, state-machine rules or a genuinely independent reference. State preconditions, invalid-input behavior and equality/tolerance policy. A round trip can hide matching encoder/decoder bugs; retain independent examples and one-sided invariants. Never define correctness as whatever the subject returns.
2. Choose the lightest supported tool: Hypothesis for suitable Python properties, the project's native property/fuzz tooling, or an explicitly labeled bounded generator. Inspect installed versions and existing configuration before adding dependencies or APIs. Random example loops are not automatically coverage-guided fuzzing; property tests are not a full penetration test.
3. Design generators for semantic boundaries: empty/single/duplicate/extreme values, Unicode/bytes, null/nonfinite/bool numeric cases, structured schema variants, and valid versus malformed inputs. Construct valid domains directly instead of rejecting almost all generated data. Preserve required correlations/constraints without excluding the known failure. Model only accepted state transitions; unknown retry/authority policy is not an invented invariant.
4. Read [generated-test-checks.md](references/generated-test-checks.md). Set explicit finite budgets for examples/iterations, input size/depth, state steps, memory/process resources and wall time appropriate to the target. Isolate test-owned state and external effects; never direct a corpus at production/customer endpoints, files or paid tools merely because fuzzing is requested.
5. Execute the focused experiment, inspect health checks and distinguish subject failures, invalid generator assumptions, harness failures, timeouts and nondeterminism. Do not suppress health checks, deadline failures or shrinking without a justified recorded reason. Capture seed/settings/tool/runtime and sanitized minimal input or reproduction token where supported; a seed alone may not replay across versions.
6. Retain ordinary failing cases when accepted intent is violated. Preserve a minimized explicit example/regression and replay it through the actual target, keeping broad generated exploration separately budgeted. Tests-only work does not authorize a product fix, target threshold change or xfail of a required defect. Report explored domain and limits; finite green sampling is not proof over all inputs or schedules.

Use [generated-test-record.md](assets/generated-test-record.md). For DS/GenAI, generated schema/alignment checks validate software invariants; they do not establish independent model quality, realistic data distributions or adversarial security coverage.

## Hand off

Execute only checks within the requested scope and an appropriate authorized environment. Preserve normal runner failures, including collection/no-tests errors and missing or skipped required cases. Do not weaken assertions, baselines or targets to obtain green results. Assessment/modeling-only requests produce evidence and remedies rather than silently modifying code or running attacks.

Retain the release policy when evaluating or preparing a candidate: thorough relevant local checks, mandatory candidate-matched pytest unit and applicable integration/contract/regression CI gates for Python (native equivalents elsewhere), safe candidate/server smoke before promotion and basic post-deployment verification.

Report concrete outcomes, residual risk and scoped next work. Do not deploy, provision infrastructure, rotate real secrets, publish shared test/broker results or train/download models merely to apply this skill.

Record the result in [the record template](assets/generated-test-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
