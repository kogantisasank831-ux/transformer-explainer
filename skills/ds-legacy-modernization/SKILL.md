---
name: ds-legacy-modernization
description: Migrate a legacy system incrementally with preserved contracts, shadow comparison and cutover gates. Use for strangler or rewrite projects.
---

# Legacy Modernization

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Do not infer business acceptance from existing code or from a proposed technical default.

## Establish the modernization case

1. State the concrete pressure: unsupported runtime, maintenance burden, reliability/security risk, deployment constraint or change bottleneck. Map the requested legacy path, consumers, dependencies, data/model artifacts, scheduled jobs and observed operating behavior. Compare current behavior with accepted rules and capture evidence limits. A broad rewrite is not the default remedy.
2. Define preserved contracts and explicit intended behavior changes. Characterize representative success, validation, error, side-effect and recovery cases before replacing consequential code. Do not bless an authorization defect or leakage merely because legacy code exhibits it; separate defect correction and its acceptance/rollout from structural equivalence.
3. Compare practical alternatives: minimal patch, supported dependency/runtime upgrade, wrapper/adapter, component extraction, incremental replacement or justified rewrite. Evaluate effort/uncertainty, team/tool constraints, cost and reversible scope without invented commitments. Choose a bounded first slice with explicit consumers and success evidence.
4. Read [modernization-checks.md](references/modernization-checks.md). Plan old/new coexistence, schema/artifact compatibility, authority over reads/writes, backfill/reconciliation, feature routing, observability and consumer migration. Shadow runs must isolate or suppress side effects; an ungoverned dual write can corrupt state. Identify irreversible operations and recovery checkpoints before cutover.
5. Define dependency-ordered slices, compatibility adapters, verification and cutover gates. Link rules to code/test evidence; assign owners where known and keep unknowns explicit. Use approved business equality/tolerance/quality criteria; do not change model thresholds or denominator definitions to claim equivalence. Define rollback limits when new writes cannot be read by old code.
6. For planning-only work, deliver the concrete plan and do not execute migration. If implementation is requested, execute only the authorized slice, preserve compatible paths while consumers coexist, run meaningful baseline/new checks and record evidence. Do not remove the legacy path until consumer migration, comparison, state recovery and release/operating criteria are satisfied.

Use [modernization-plan.md](assets/modernization-plan.md) for a substantial effort. Update project logic and relevant decisions as accepted changes land. Keep decommissioning, full capacity/security/model evaluation and deployment as separately authorized activities rather than claiming them from a local modernization step.

## Hand off

Assert observable behavior, boundaries and failure paths; preserve existing tests.

A written workflow or local pass does not establish remote CI success, operational readiness or deployment authorization.

Do not deploy, rotate real credentials, train/download models or provision infrastructure merely to apply this skill.

Record the result in [the record template](assets/modernization-plan.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-repository-assessment](../ds-repository-assessment/SKILL.md), [ds-test-implementation](../ds-test-implementation/SKILL.md).
