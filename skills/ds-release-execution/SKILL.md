---
name: ds-release-execution
description: Deploy one exact candidate, widen exposure in gated stages, and roll back or roll forward when it fails. Use for any release to a real environment.
---

# Release Execution

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Derive authorization from the user's current request, prior session authorization, and applicable environment policy; do not ask again when it is already established.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| deploy | Ship one authorized candidate to one target | [references/deploy.md](references/deploy.md) |
| progressive | Canary, percentage or cohort rollout with analysis gates | [references/progressive.md](references/progressive.md) |
| recovery | A release failed: stabilize, roll back, roll forward or compensate | [references/recovery.md](references/recovery.md) |

## Hand off

Never claim deployment, rollout, rollback, recovery, compatibility, or effective state from a plan or command alone.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-smoke-release-verification](../ds-smoke-release-verification/SKILL.md), [ds-observability-slos](../ds-observability-slos/SKILL.md).
