---
name: ds-model-evaluation-release-gates
description: Evaluate an exact model or prompt version against accepted quality, fairness and safety gates before release. Use for model release decisions.
---

# Model Evaluation and Release Gates

Decide whether an exact model (or prompt) version may be released, against gates written before looking at results.

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal, confidential, licensed and model-sensitive data.

## Steps

1. **Write the evaluation contract.** Read [checks.md](references/checks.md). Record the decision supported, intended and excluded use, prediction or generation unit, operating environment, affected groups, error consequences, human role, baseline, exact candidate (model, tokenizer, preprocessing, threshold, config), owners and release authority.
2. **Fix each gate before results**: metric or rubric, population and slices, direction, threshold or non-inferiority margin, sample requirement, uncertainty method, severity, owner and failure action. Keep capability, system behavior, safety and security, usability, performance and cost, legal and policy, and operational readiness separate; one aggregate score cannot waive another gate.
3. **Build independent, representative evidence** with [evidence.md](references/evidence.md): dataset record, locked split, coverage of rare and failure cases, task-appropriate metrics, human and judge scoring rules.
4. **Quantify the comparison and harms**: effect sizes with uncertainty against baseline, slices and distributions, robustness, fairness, privacy, safety and abuse, plus end-to-end serving latency, cost, compatibility and fallback (details in evidence.md).
5. **Gate the deployable artifact.** Run gates on the immutable artifact and exact runtime config; check reproducible loading, signatures, dependencies, license and provenance, observability and monitoring thresholds, feedback and appeal paths, rollback and fallback compatibility, capacity and runbooks, all linked to the candidate digest. Missing, skipped, stale or failed required gates block release unless the accountable risk owner records a scoped exception with rationale, expiry and controls. Keep evaluator and approver independent in proportion to impact. Outcome: accepted, rejected, conditional or inconclusive; never average failures away.
6. **Stage exposure.** Where required, gather separately authorized shadow, canary or experiment evidence before broad release, and monitor the same definitions for quality, fairness and safety changes, accounting for delayed labels.

## Hand off

A registry stage change, model card or leaderboard rank does not approve release. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-model-serving-inference-optimization](../ds-model-serving-inference-optimization/SKILL.md), [ds-ai-production-monitoring](../ds-ai-production-monitoring/SKILL.md).
