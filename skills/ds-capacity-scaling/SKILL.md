---
name: ds-capacity-scaling
description: Forecast demand, design how the system scales, and tune autoscaling control loops. Use for capacity plans, scale architecture or autoscaler changes.
---

# Capacity and Scaling

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| capacity | Forecast demand and resources for a planning decision | [references/capacity.md](references/capacity.md) |
| architecture | Design state-aware scale paths and degradation | [references/architecture.md](references/architecture.md) |
| autoscaling | Configure and verify scale-up and scale-down behavior | [references/autoscaling.md](references/autoscaling.md) |

## Hand off

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-load-stress-testing](../ds-load-stress-testing/SKILL.md), [ds-cost-resource-optimization](../ds-cost-resource-optimization/SKILL.md).
