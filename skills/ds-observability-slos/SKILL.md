---
name: ds-observability-slos
description: Add privacy-safe logs, metrics and traces, then define user-centered SLOs and actionable alerts on them. Use for telemetry, dashboards, SLOs or paging.
---

# Observability and SLOs

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep collection and tests privacy-safe, and keep mutations or deliberate faults within the explicitly authorized environment, resources, duration, and blast radius.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| telemetry | Logs, metrics, traces and correlation for diagnosis | [references/telemetry.md](references/telemetry.md) |
| slos | SLIs, SLOs, error budgets and actionable alerts | [references/slos.md](references/slos.md) |

## Hand off

Never claim observability, SLO compliance, resilience, fault tolerance, backup integrity, or disaster recovery from configuration or a successful command alone.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-runbooks-operational-handover](../ds-runbooks-operational-handover/SKILL.md), [ds-incident-response-postmortems](../ds-incident-response-postmortems/SKILL.md).
