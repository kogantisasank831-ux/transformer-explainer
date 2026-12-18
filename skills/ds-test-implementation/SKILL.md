---
name: ds-test-implementation
description: "Write and run executable tests at the right boundary: unit, integration, contract, end-to-end or regression. Use when creating or fixing tests for accepted behavior."
---

# Test Implementation

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Verify any active candidate, branch, commit and dirty state before resuming.

Define the observable oracle independently of the implementation. Keep accepted intent, observed legacy behavior and unresolved decisions distinct. Do not freeze a known defect as correct behavior, invent missing policy/quality thresholds or weaken an assertion to match current output.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| unit | Isolated logic with controlled dependencies | [references/unit.md](references/unit.md) |
| integration | Real databases, brokers, caches or services behind an adapter | [references/integration.md](references/integration.md) |
| contract | Consumer and provider agree on an API, event or schema | [references/contract.md](references/contract.md) |
| end-to-end | A complete user or business journey through deployed parts | [references/end-to-end.md](references/end-to-end.md) |
| regression | Lock a fixed defect or accepted behavior against change | [references/regression.md](references/regression.md) |

## Hand off

Inspect collection and run the smallest meaningful requested suite plus affected checks. Record the exact command, environment, candidate/source and relevant config/data/model identities, counts, failures, skips and artifacts. Preserve runner exit codes: no collected tests, missing required dependencies, collection errors, timeouts and skipped required cases are not passes. Use only defined paths/profiles and registered markers.

Keep a tests-only request scoped to tests and necessary test configuration/fixtures. Report discovered defects with reproducing cases; do not silently fix production code, alter public contracts or deploy. If fixes are also requested, implement them separately and retain before/after evidence where feasible. During active testing, update `WORK_PROGRESS.md` with the exact candidate, commands, failures/skips, next case and blocker. At closeout, update only actual verification evidence and test links in `PROJECT_LOGIC.md`; do not turn a passing test into business acceptance or deployment status. Remove completed test-session detail from the active file.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-code-review](../ds-code-review/SKILL.md), [ds-ci-cd-pipelines](../ds-ci-cd-pipelines/SKILL.md).
