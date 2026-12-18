---
name: ds-performance-engineering
description: Find where time and memory go, fix the dominant cost, and gate future regressions with repeatable benchmarks. Use for slowness or perf gates.
---

# Performance Engineering

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| profiling | A measured slowdown or resource hotspot to diagnose and fix | [references/profiling.md](references/profiling.md) |
| benchmarking | Repeatable benchmarks and baselines that block regressions | [references/benchmarking.md](references/benchmarking.md) |

## Hand off

This workflow does not itself authorize production traffic generation, data replay, destructive recovery, deployment, or risk acceptance.

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-load-stress-testing](../ds-load-stress-testing/SKILL.md), [ds-query-optimization](../ds-query-optimization/SKILL.md).
