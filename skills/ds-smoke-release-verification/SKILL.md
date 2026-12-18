---
name: ds-smoke-release-verification
description: Create or execute small safe smoke and release-verification checks for a named backend or data science candidate/environment before promotion or after rollout. Match immutable artifact/config/model identity, inspect required CI evidence and exercise readiness, authority, dependencies and one representative journey as applicable. Distinguish diagnostic checks from stage eligibility and deployment authorization. Do not replace deep tests, load/security/model evaluation, production-readiness review or deployment execution.
---

# Smoke and Release Verification

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep accepted intent, observations, hypotheses, proposed controls and unknowns distinct.

## Establish candidate and stage

1. Identify requested environment, promotion or post-rollout stage, expected immutable commit/artifact digest, relevant config/model/data versions and trusted provenance source. Read actual required CI/unit/integration/contract/regression evidence for that candidate, not an unrelated green run. Keep missing/mismatched/skipped required gates blocking stage eligibility; authorized diagnostic smoke may still gather evidence without granting release approval.
2. Confirm exact allowed target and safe synthetic/test-tenant identity, credentials references, representative journey and any permitted effects/cleanup. Prefer read-only or already approved bounded fixture operations. Do not discover/probe arbitrary hosts, reset shared databases, send real notifications or run deep/fuzz/load/full unit suites against live users. Running smoke does not authorize deployment or traffic changes.
3. Read [smoke-gate-checks.md](references/smoke-gate-checks.md). Define a small explicit case set: health/readiness, deployed artifact/config/model identity, authentication and relevant object/tenant authorization, critical dependency wiring and one meaningful safe outcome. Health alone or a mocked handler response cannot establish a working deployed path. Unknown required routes/policies remain missing rather than fabricated.
4. Verify identity from available trusted deployment/runtime evidence and compare it to the candidate before consequential checks. A self-reported version string alone may not attest the running digest; record provenance limits. Use finite request/poll deadlines and safe redacted diagnostics. Preserve wrong-version, timeout, unexpected status/content and skipped/missing required case outcomes as failures or unknowns.
5. Execute only authorized checks, observing terminal response/schema/content and applicable dependencies/effects. Cleanup owned fixtures even on failure and record uncertain effects or cleanup errors. For ML/GenAI use a small approved fixture to verify load/version/schema and basic wiring; this is not a statistically valid quality evaluation.
6. Report gate-by-gate PASS, FAIL, UNKNOWN, NOT YET DUE or N/A with evidence and scope reason. Promotion requires all due mandatory gates pass; a smoke pass cannot override failed CI or absent provenance. Failed post-deployment verification prevents declaring release success and invokes the documented recovery process within actual authorization; don't blindly roll back incompatible data/schema or execute recovery from a verification-only request.

Use [smoke-verification-record.md](assets/smoke-verification-record.md). Keep local fixture results, candidate-server evidence and actual promotion distinct; do not claim a deployed digest or release approval from a simulated server.

## Hand off

Execute only checks within the requested scope and an appropriate authorized environment. Preserve normal runner failures, including collection/no-tests errors and missing or skipped required cases. Do not weaken assertions, baselines or targets to obtain green results. Assessment/modeling-only requests produce evidence and remedies rather than silently modifying code or running attacks.

Retain the release policy when evaluating or preparing a candidate: thorough relevant local checks, mandatory candidate-matched pytest unit and applicable integration/contract/regression CI gates for Python (native equivalents elsewhere), safe candidate/server smoke before promotion and basic post-deployment verification.

Report concrete outcomes, residual risk and scoped next work. Do not deploy, provision infrastructure, rotate real secrets, publish shared test/broker results or train/download models merely to apply this skill.

Record the result in [the record template](assets/smoke-verification-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
