# Unit Test Creation mode

Part of [ds-test-implementation](../SKILL.md). Record with [the unit record](../assets/unit-record.md).

## Build focused behavioral cases

1. Select a cohesive behavior and stable boundary, not every private method. Map accepted success, boundary, invalid-input and failure outcomes to cases with clear names/rule IDs. Inspect existing coverage and avoid duplicating cases or imposing arbitrary coverage quotas on a small change.
2. Arrange minimal synthetic fixtures and independently specified expected outputs. Use parameterization for genuine case families with meaningful IDs. Assert outputs, errors, mutation/immutability, ordering and consequential effects as applicable; checking only type, truthiness or absence of an exception rarely proves the rule.
3. Separate pure/domain behavior from real I/O. Inject or patch clocks, randomness, environment, clients and expensive model/tool boundaries at the name used by the subject. Use spec-constrained fakes/mocks when appropriate and assert semantic calls/counts only where effects are contractual. Do not mock the function under test or its entire decision path, nor assert incidental private call order.
4. Read [unit-test-checks.md](unit-checks.md). Use fixtures with narrow ownership and safe teardown; avoid shared mutable state, test-order dependencies, real secrets/network access, full training or live paid/GPU calls in ordinary unit tests. Follow existing async test support; do not add a plugin or nested event-loop runner without checking the project's model.
5. Implement readable tests with arrange/act/assert separation and informative assertions. Verify that representative negative cases would reject an incorrect result or expose the supplied defect; do not introduce a broad mutation campaign for a small request. Confirm the test imports the actual subject rather than an accidental copy in the test tree.
6. Run collection and the focused suite. If accepted behavior fails, retain a normal failing regression and report it; don't mark a mandatory defect xfail or assert the bug to make green. Broaden only for implicated regressions or failures. When a test needs a real database/queue/model, classify it honestly and route that boundary to the appropriate available workflow.

Use [unit-test-record.md](../assets/unit-record.md) for the rule/case map and results. Unit assertions about adapter calls establish orchestration under controlled responses, not real transaction/permission enforcement, provider compatibility or statistical model quality.
