---
name: ds-application-security
description: Review code for exploitable flaws and test running applications and APIs for them. Use for secure code review or application and API security testing.
---

# Application Security

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| review | Static review of a diff or component for security defects | [references/review.md](references/review.md) |
| testing | Bounded dynamic tests against an authorized running app or API | [references/testing.md](references/testing.md) |

## Hand off

Use meaningful pytest checks for Python and native tools elsewhere, with synthetic identities/data, independent expected outcomes, controlled clocks/dependencies and owned-resource cleanup.

Redact secrets and sensitive records from examples/reports. Do not deploy, alter real identities/permissions, rotate live credentials, contact unrelated hosts or publish findings to others merely to apply this workflow. Review/tests-only requests do not authorize silent product remediation.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-vulnerability-remediation](../ds-vulnerability-remediation/SKILL.md), [ds-threat-modeling](../ds-threat-modeling/SKILL.md).
