---
name: ds-unit-test-creation
description: Create or improve focused unit tests for backend and data science code from accepted rules and stable interfaces. Use for pure transformations, domain decisions, validators, service orchestration with controlled dependencies and defect-level cases. Prefer pytest for Python, independent oracles and deterministic fixtures. Keep tests-only scope and distinguish mocked behavior from real integration, model quality or deployment evidence.
---

# Unit Test Creation

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Verify any active candidate, branch, commit and dirty state before resuming.

Define the observable oracle independently of the implementation. Keep accepted intent, observed legacy behavior and unresolved decisions distinct. Do not freeze a known defect as correct behavior, invent missing policy/quality thresholds or weaken an assertion to match current output.

## Build focused behavioral cases

1. Select a cohesive behavior and stable boundary, not every private method. Map accepted success, boundary, invalid-input and failure outcomes to cases with clear names/rule IDs. Inspect existing coverage and avoid duplicating cases or imposing arbitrary coverage quotas on a small change.
2. Arrange minimal synthetic fixtures and independently specified expected outputs. Use parameterization for genuine case families with meaningful IDs. Assert outputs, errors, mutation/immutability, ordering and consequential effects as applicable; checking only type, truthiness or absence of an exception rarely proves the rule.
3. Separate pure/domain behavior from real I/O. Inject or patch clocks, randomness, environment, clients and expensive model/tool boundaries at the name used by the subject. Use spec-constrained fakes/mocks when appropriate and assert semantic calls/counts only where effects are contractual. Do not mock the function under test or its entire decision path, nor assert incidental private call order.
4. Read [unit-test-checks.md](references/unit-test-checks.md). Use fixtures with narrow ownership and safe teardown; avoid shared mutable state, test-order dependencies, real secrets/network access, full training or live paid/GPU calls in ordinary unit tests. Follow existing async test support; do not add a plugin or nested event-loop runner without checking the project's model.
5. Implement readable tests with arrange/act/assert separation and informative assertions. Verify that representative negative cases would reject an incorrect result or expose the supplied defect; do not introduce a broad mutation campaign for a small request. Confirm the test imports the actual subject rather than an accidental copy in the test tree.
6. Run collection and the focused suite. If accepted behavior fails, retain a normal failing regression and report it; don't mark a mandatory defect xfail or assert the bug to make green. Broaden only for implicated regressions or failures. When a test needs a real database/queue/model, classify it honestly and route that boundary to the appropriate available workflow.

Use [unit-test-record.md](assets/unit-test-record.md) for the rule/case map and results. Unit assertions about adapter calls establish orchestration under controlled responses, not real transaction/permission enforcement, provider compatibility or statistical model quality.

## Hand off

Inspect collection and run the smallest meaningful requested suite plus affected checks. Record the exact command, environment, candidate/source and relevant config/data/model identities, counts, failures, skips and artifacts. Preserve runner exit codes: no collected tests, missing required dependencies, collection errors, timeouts and skipped required cases are not passes. Use only defined paths/profiles and registered markers.

Keep a tests-only request scoped to tests and necessary test configuration/fixtures. Report discovered defects with reproducing cases; do not silently fix production code, alter public contracts or deploy. If fixes are also requested, implement them separately and retain before/after evidence where feasible. During active testing, update `WORK_PROGRESS.md` with the exact candidate, commands, failures/skips, next case and blocker. At closeout, update only actual verification evidence and test links in `PROJECT_LOGIC.md`; do not turn a passing test into business acceptance or deployment status. Remove completed test-session detail from the active file.

Record the result in [the record template](assets/unit-test-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
