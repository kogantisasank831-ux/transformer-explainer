---
name: ds-capacity-planning
description: Create or review evidence-based capacity plans for backend and data science systems. Use for demand forecasts, service-demand units, measured resource curves, failure reserve, provisioning lead time, quota constraints, growth scenarios, headroom, and cost-aware capacity decisions. Keep forecasts, measured capacity, configured capacity, and observed production behavior distinct.
---

# Capacity Planning

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the planning decision

1. Name the service or workflow boundary, owner, regions and failure domains, planning horizon, procurement or quota lead time, accepted availability and recovery requirements, budget boundary, and the decision this plan supports. Record current deployed and usable capacity separately. A resource inventory is not a capacity plan.
2. Read [the capacity checks](references/checks.md). Express demand in service units that drive work: requests or transactions by journey, events or bytes, jobs, records, tokens, model invocations, GPU-seconds, concurrent sessions, storage growth, or another measured unit. User count alone is usually insufficient. Define peak window, geographic and tenant distribution, payload or sequence distribution, cache state, background work, and dependency demand.
3. Build an evidence-linked demand forecast beyond the longest acquisition or provisioning lead time. Separate organic trend, seasonality, launches, migrations, campaigns, contractual commitments, and one-time events. Produce base, high, and accepted worst-case scenarios with assumptions, uncertainty, and sensitivity. Reconcile prior forecasts with actual demand before reusing the method.

## Convert demand to service capacity

Derive resource-to-service curves from representative load tests, production telemetry, profiles, and engine or vendor limits. For each tier, identify the first limiting resource and the range where latency, errors, queues, quality, and correctness remain acceptable. Account for CPU, memory, allocation, disk and network I/O, connections, file descriptors, database/cache/broker limits, storage and retention, external quotas, accelerators, model memory, token throughput, and data-transfer limits as applicable.

State scale-unit granularity and efficiency. Capacity does not necessarily grow linearly: coordination, sharding, cache behavior, batching, compaction, synchronization, hot keys, and dependency ceilings can change the curve. Use Little's Law only for a stable boundary with consistent arrival, completion, and time definitions; record when its assumptions do not hold.

Calculate required capacity per scenario from measured sustainable service capacity, then apply accepted operating headroom, redundancy, maintenance reserve, and failure-domain survival. Do not double-count reserve already embedded in a benchmark or provider limit. End-to-end capacity is constrained by the narrowest tier, shared dependency, quota, or operational bottleneck, not the sum of nominal instances.

## Produce an actionable plan

For each horizon, record required, available, committed, and shortfall capacity with acquisition lead time, cost range, owner, and trigger date. Include reservations or quotas, licenses, IPs, storage growth and cleanup, database connection budgets, warm pools, model or index footprints, and human operations constraints where material. Evaluate rightsizing, demand shaping, efficiency work, architectural changes, and additional capacity without assuming autoscaling creates unavailable underlying capacity.

Define leading indicators, forecast review cadence, reorder or scale triggers, and contingency actions for forecast error or delayed supply. Validate the plan with representative benchmarks and failure-reserve exercises appropriate to the claim. Report forecast uncertainty and maximum measured safe conditions; never turn an unvalidated spreadsheet estimate into a production-capacity claim.

## Hand off

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
