---
name: ds-performance-regression-benchmarking
description: Create or review repeatable performance regression benchmarks for backend and data science code. Use for micro, component, API, pipeline, model, and end-to-end benchmarks; controlled environments; warm-up; repeated measurement; statistical thresholds; immutable baselines; dedicated CI runners; and regression diagnosis. Preserve correctness and classify noisy evidence as inconclusive rather than silently accepting a new baseline.
---

# Performance Regression Benchmarking

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the benchmark contract

1. Name the decision, operation, accepted correctness oracle, metric, unit, input/data/model identity, candidate and baseline revisions, environment, configuration, resource limits, and performance budget. Separate micro, component, endpoint, pipeline, model, and end-to-end benchmarks; one level cannot silently stand in for another.
2. Read [the benchmark checks](references/checks.md). Choose representative parameter ranges and adversarial sizes or distributions that expose relevant complexity, hot and cold paths, cache state, serialization, database or network behavior, batching, compilation, model loading, accelerator transfer, and concurrency as applicable. Keep fixtures immutable or versioned.
3. Pin or record hardware, runner image, OS/kernel, runtime/compiler, dependency lock, CPU and memory limits, power settings when controllable, accelerator and driver, topology, services, data, config, and background work. Use a dedicated or characterized runner for gates. Results from materially different environments are separate series.

## Measure repeatably

Warm up until the relevant runtime, JIT, cache, pool, model, or kernel reaches the defined state; keep cold-start benchmarks separate. Calibrate iteration size so timer resolution and harness overhead are small relative to the operation. Run independent repetitions, randomize or counterbalance candidate order when interference matters, and record raw samples, failures, throttling, frequency changes, allocation/GC, I/O, and system noise.

Report an appropriate distribution such as median and percentiles with sample count and variability or confidence interval. Define outlier handling before inspection and retain raw results. Do not gate on a single wall-clock reading or hide ordinary slow samples. For throughput, latency, memory, allocation, storage, GPU, energy, or cost, specify the measurement boundary and correctness/quality guardrail.

## Govern baselines and gates

Use an immutable, identifiable accepted baseline built and measured under a comparable contract. Set absolute budgets and/or relative regression thresholds above the characterized noise floor, with directionality and treatment of improvements, failures, timeouts, missing samples, and insufficient confidence. A noisy or incomparable result is inconclusive and must not automatically pass.

Keep a fast stable benchmark subset on exact candidates in CI and run longer or hardware-specific suites on dedicated scheduled or pre-release infrastructure. Preserve raw artifacts, environment fingerprints, summaries, and trend history. Require explicit review and rationale to update a baseline; never auto-bless the current result merely to make a gate green.

For DS/ML, version data, preprocessing, model, precision, batch and sequence shapes, device placement, compilation, quality metrics, and stochastic controls. A faster result that violates accuracy, safety, freshness, fairness, or output equivalence is not an acceptable improvement.

## Confirm and diagnose a regression

Rerun comparable samples, check environment drift, and use paired/interleaved experiments where suitable. Once the regression is repeatable, narrow it with version bisection, profiling, query plans, allocation or I/O tracing, and component benchmarks. Verify the fix against the same contract plus meaningful functional tests. Report the affected scope and uncertainty; a microbenchmark improvement alone does not prove end-to-end benefit or deployed capacity.

## Hand off

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
