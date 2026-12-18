---
name: ds-resilience-engineering
description: Bound failure with timeouts, retries, isolation and degradation, and prove it with authorized fault-injection experiments. Use for resilience design or chaos tests.
---

# Resilience Engineering

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep collection and tests privacy-safe, and keep mutations or deliberate faults within the explicitly authorized environment, resources, duration, and blast radius.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| design | Timeouts, retries, circuit breakers, bulkheads, degradation | [references/design.md](references/design.md) |
| chaos | One authorized fault experiment with abort conditions | [references/chaos.md](references/chaos.md) |

## Hand off

Never claim observability, SLO compliance, resilience, fault tolerance, backup integrity, or disaster recovery from configuration or a successful command alone.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-load-stress-testing](../ds-load-stress-testing/SKILL.md), [ds-observability-slos](../ds-observability-slos/SKILL.md).
