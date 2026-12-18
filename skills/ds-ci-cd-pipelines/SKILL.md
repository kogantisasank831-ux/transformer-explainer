---
name: ds-ci-cd-pipelines
description: Build CI pipelines that test the exact candidate and CD pipelines that promote it through protected environments. Use when creating or fixing pipelines.
---

# CI/CD Pipelines

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| ci | Candidate validation: build, test gates, caching, required checks | [references/ci.md](references/ci.md) |
| cd | Promotion through environments with approvals and protected credentials | [references/cd.md](references/cd.md) |

## Hand off

This workflow does not itself authorize package or image publication, infrastructure apply, credential changes, protected-setting changes, deployment, production traffic, or risk acceptance.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-production-readiness-review](../ds-production-readiness-review/SKILL.md), [ds-release-execution](../ds-release-execution/SKILL.md).
