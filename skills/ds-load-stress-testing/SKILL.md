---
name: ds-load-stress-testing
description: Run authorized load tests at expected traffic, and stress, spike or soak tests beyond it. Use to verify throughput, latency, limits and recovery.
---

# Load and Stress Testing

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| load | Expected traffic against accepted latency and error gates | [references/load.md](references/load.md) |
| stress | Beyond limits, sudden surges or long endurance runs | [references/stress.md](references/stress.md) |

## Hand off

This workflow does not itself authorize production traffic generation, data replay, destructive recovery, deployment, or risk acceptance.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-performance-engineering](../ds-performance-engineering/SKILL.md), [ds-capacity-scaling](../ds-capacity-scaling/SKILL.md).
