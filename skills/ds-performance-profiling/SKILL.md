---
name: ds-performance-profiling
description: Profile scoped backend and data science code to locate measured CPU, memory, allocation, I/O, lock, async, GPU, and accelerator costs. Use after a reproducible performance symptom or before targeted optimization. Select tools by resource hypothesis, control profiler overhead, preserve correctness, and distinguish local profiles from production behavior.
---

# Performance Profiling

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Reproduce the performance symptom

1. Define the accepted performance question, operation, input/data/model, environment, candidate/config, concurrency, warm-up, resource limits, and measured symptom. Capture wall time, CPU, memory, I/O, queue/lock wait, network/dependency, GPU, and accelerator metrics available at the system boundary. A profiler should answer a hypothesis, not replace a baseline.
2. Establish correctness and repeatability before profiling. Use representative input size/distribution and multiple runs; separate cold start, steady state, cache state, compilation/kernel warm-up, model loading, and teardown. Pin relevant variables and record noise sources such as shared hosts, power management, garbage collection, and background work.
3. Read [the profiling checks](references/checks.md). Form a resource hypothesis and select the least intrusive tool: sampling profiler for production-like CPU stacks, deterministic tracing for bounded development call counts, allocation/heap profiler for memory, system tracing for I/O/scheduling, async/task instrumentation for waits, database plan/telemetry for queries, and framework/vendor tools for GPU kernels and transfers.

## Attribute time and memory correctly

Interpret inclusive/cumulative versus self time, call/sample count, callers/callees, blocking versus on-CPU time, and profiler overhead. Confirm hotspots with a second measurement or narrower experiment. High cumulative time may be many cheap calls; high self time may be work in one function. Sampling absence is not proof a short path costs nothing.

For memory, distinguish peak resident set, live heap, allocation churn, retained objects, fragmentation, native allocations, mapped files, GPU reserved versus allocated memory, and leaks across iterations. Take comparable snapshots and identify ownership/lifetime. Do not expose secrets or personal data in heap dumps, traces, arguments, or exported profiles.

For async/concurrent systems, measure event-loop lag, runnable versus blocked time, locks, queues, pool wait, context switches, cancellation, and backpressure. For DS/ML, split data loading/preprocessing, host-to-device transfer, kernel execution, synchronization, compilation, batching/padding, collective communication, and postprocessing. Synchronize measurement only where the framework requires it, noting the effect.

## Change one dominant cost

Propose the smallest change tied to measured evidence: algorithm/data structure, batching/vectorization, allocation/lifetime, I/O reduction, query/access pattern, concurrency bound, serialization, kernel/fusion, or caching. Preserve accepted behavior and resource limits. Do not optimize a microbenchmark at the expense of end-to-end latency, memory, quality, fairness, or operational clarity.

Re-run the same baseline without and with profiling, then after the change. Compare distributions, resource use, correctness, and profiler overhead. Use a statistical benchmark or load test for throughput/tail claims; a profile locates cost but does not establish capacity.

## Hand off

This workflow does not itself authorize production traffic generation, data replay, destructive recovery, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
