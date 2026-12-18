---
name: ds-production-readiness-review
description: Decide whether an exact release candidate may ship, from CI, security, performance and recovery evidence (gate G5). Use before a release.
---

# Production Readiness Review

Decide whether one exact, immutable release candidate may move to a named stage, from evidence tied to that candidate. A review does not deploy anything.

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Steps

1. **Fix the decision.** Name the environment and stage: candidate deployment, staging promotion, production promotion or post-rollout verification. Record source and artifact digest and config, schema, data, model and prompt versions. Link every report to the candidate, environment, time and scope; stale, unrelated or unverifiable evidence does not prove a gate. Record known risks, rollback limits, owners and decision authority. Silence or a ticked checklist is never sign-off.
2. **Assess each applicable gate** with [release-gates.md](references/release-gates.md), recording basis, candidate evidence, limits, outcome and owner:
   - Accepted behavior and contract compatibility; severe correctness, authorization, data-integrity or scientific-validity defects need a resolved disposition.
   - Local evidence where required and mandatory CI pytest unit and integration results for Python candidates. Failed, interrupted, cancelled, timed-out, missing or skipped required suites block; a green badge does not prove the tests ran.
   - Real pipeline enforcement, artifact lineage and repository or environment rules when accessible. YAML, a local pass, another commit's run or an unexecuted plan is not the CI gate.
   - Safe smoke checks on the candidate server before production promotion, and post-deploy verification of the promoted artifact before calling a rollout successful. A future stage's checks are not required early.
   - Model, data, prompt and RAG quality, leakage and inference parity, permissions and grounding, artifact versions, separate from unit tests and HTTP success (N/A for ordinary backends, with reason).
   - Measured NFRs, dependency and capacity limits, security, privacy and egress, secrets and config, backup, restore and migration integrity, operational signals, runbooks, ownership and recovery. Missing evidence is unknown, never an invented pass or finding.
3. **Decide.** Each gate is PASS, FAIL, UNKNOWN, NOT YET DUE (later stage only) or NOT APPLICABLE, with evidence. Any `UNKNOWN/FAIL` on a gate required now blocks the stage. Record `G5_EXACT_CANDIDATE` in project logic: pass only when the immutable candidate identity and every gate required now pass; stale or mismatched evidence, a skipped required suite, a missing pipeline dependency or unit-only evidence keeps it blocked, and G5 is never not applicable. Say READY FOR [stage] or NOT READY with exact blockers, plus independent preparation that can proceed.
4. **Keep exceptions honest.** Recommendations stay separate from blockers. A risk exception records authorized owner, scope, justification, expiry and residual exposure; the user's mandatory CI and smoke gates are never waived silently. Do not turn hypothetical risks or preferred patterns into new obligations, or claim compliance, capacity, quality or recovery from design documents.
5. **Deliver** with [readiness-review.md](assets/readiness-review.md): candidate and stage, gate matrix, checks actually run, missing evidence, risk dispositions, bounded remediation and re-review triggers, with credentials and sensitive data redacted. When docs are in scope, store the record in release records, link it from the logic index and keep earlier candidates' decisions.

## Hand off

Hand over release prerequisites and the recovery plan. READY does not execute deployment, override the user's permission or prove later-stage success. Add the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-release-execution](../ds-release-execution/SKILL.md), [ds-smoke-release-verification](../ds-smoke-release-verification/SKILL.md).
