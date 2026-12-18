---
name: ds-load-testing
description: Design and execute authorized load tests for backend and data science systems under expected traffic. Use for workload modeling, concurrency or arrival rates, scenario mixes, latency and error thresholds, dependency capacity, autoscaling observations, and performance regression evidence. Start with smoke validation and distinguish generator limits from system behavior.
---

# Load Testing

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Build an accepted workload model

1. Define the decision the test supports, system boundary, authorized environment, candidate/config/data identity, topology, dependencies, and safety owner. Derive scenario mix, arrival rate or concurrency, think time, session behavior, request/response sizes, tenant/key distribution, cache hit state, background work, duration, and ramp from production evidence or accepted projections. Label assumptions.
2. Read [the load-test checks](references/checks.md). Choose an open model for externally imposed arrival rates or a closed model for a bounded user/worker population, and explain the choice. Avoid coordinated omission and client-side pacing that hides server delay. Model retries only as real clients would; an uncontrolled retry storm changes the workload.
3. Define measurable gates before execution: per-scenario latency percentiles, throughput, error/timeout rate, correctness or invariant checks, queue depth/age, resource saturation, dependency limits, and recovery. Specify populations, windows, exclusions, and failure treatment. Averages and aggregate throughput can hide a failed critical journey.

## Create production-representative scenarios

Use real supported entry points and weighted journeys, authentication/authorization, varied parameters, realistic payloads, stable test identities, and bounded test data setup/cleanup. Include reads and writes in accepted proportions. Avoid one hot synthetic key unless it reflects reality. For DS/ML, model input/token/sequence distributions, batching, model mix, cold/warm state, GPU memory, queueing, quality/error/fallback results, and rate/provider limits.

Start with a minimal smoke run to validate script assertions, correlation, data isolation, and observability. Calibrate the load generator separately: CPU, network, sockets, event loop, connection reuse, DNS/TLS, and clock synchronization. Use multiple generators only when required and verify aggregate offered versus achieved load.

## Execute safely and observe end to end

Obtain explicit authorization for the target and traffic level. Use test tenants/data and rate/abort controls; do not aim load at shared production or third-party services without permission. Monitor client, gateways, services, pools, queues, databases/caches, external dependencies, host/container, and accelerators. Record deployment/autoscaling events and candidate identity.

Ramp, hold long enough for representative steady state, then ramp down and observe recovery. Save raw results and time-aligned telemetry. Separate offered load, achieved throughput, completed work, and rejected work. If the generator saturates or observability is missing, the affected claim is inconclusive.

Repeat comparable runs to assess variance, then compare with an independently governed baseline. Diagnose saturation rather than immediately tuning. Load testing validates expected conditions; use the separate stress/spike/soak workflow for breaking point, sudden surge, or endurance objectives.

## Hand off

This workflow does not itself authorize production traffic generation, data replay, destructive recovery, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
