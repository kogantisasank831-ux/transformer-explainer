---
name: ds-query-optimization
description: Diagnose and optimize scoped database, analytical, or vector queries for backend and data science products. Use for slow queries, N+1 access, plans, indexes, joins, pagination, statistics, and workload regressions. Preserve accepted results and authorization while measuring representative before-and-after behavior on the actual supported engine.
---

# Query Optimization

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Establish a reproducible baseline

1. Identify the exact query or fingerprint, caller, accepted result semantics, authorization/tenant scope, engine/version, schema/statistics revision, parameters, data distribution, concurrency, and latency/throughput objective from accepted sources. Separate client, pool, network, lock-wait, planning, execution, serialization, and downstream time when evidence permits.
2. Capture representative before evidence with safe bindings and sanitized plans. Use production-like data volume, skew, nulls, hot/cold keys, and parameter distributions; one literal can produce a misleading plan. Record cache state, repetitions, percentiles, rows returned/scanned, I/O, memory/temp spill, locks, and planner estimate-versus-actual differences. Use `EXPLAIN ANALYZE` only where execution and side effects are safe.
3. Read [the query checks](references/checks.md). Verify correctness first: filters, joins, tenant predicates, null behavior, ordering, pagination stability, time zones, aggregation grain, and duplicate semantics. Preserve authorization independently of any performance shortcut. A faster query returning different rows is a behavior change requiring acceptance.

## Change the dominant cost

Trace N+1 and duplicate calls before tuning SQL in isolation. Consider set-based/batched access, preloading, keyset pagination, query shape, predicate sargability, join order/data types, narrower projections, pre-aggregation, and eliminating redundant work. Add or change indexes only after matching equality/range/order/include/partial predicates to the actual workload and engine behavior. Account for write amplification, storage, maintenance, uniqueness, build locks, and unused/redundant indexes.

Refresh or correct statistics when estimates are wrong; do not force a plan before understanding distribution and parameter sensitivity. Bound memory and result sizes. For analytics, verify grain, partition pruning, column projection, file layout, and shuffle/spill. For vector/hybrid retrieval, record filter selectivity, index type/parameters, recall and ranking acceptance alongside latency; an approximate index changes quality as well as speed.

## Compare under controlled conditions

Re-run the same representative cases and correctness oracle. Compare plan shape, estimates, rows, buffers/I/O, temp spill, planning/execution time, end-to-end latency, throughput, and error/timeout rate. Test concurrent workload when the accepted claim concerns production contention; a single-user microbenchmark is limited evidence. Test write paths and index creation/migration impact. Retain a safe rollback and monitor for plan regression across parameter classes and data growth.

Avoid embedding environment-specific planner toggles or hints as a universal fix. If evidence requires schema migration, caching, capacity, or application changes, hand off those bounded dependencies without claiming their results.

## Hand off

This workflow does not itself authorize production migration, deployment, data repair, traffic replay, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
