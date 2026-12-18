---
name: ds-model-serving-inference-optimization
description: Serve models reliably and make inference faster or cheaper with measured batching, caching and hardware choices. Use for model APIs.
---

# Model Serving and Inference Optimization

Serve models reliably and make inference faster or cheaper by fixing one measured bottleneck at a time, with quality held constant.

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal, confidential, licensed and model-sensitive data, and change only the authorized environment.

## Steps

1. **Define the serving contract.** Read [checks.md](references/checks.md). Record request types, arrival rate and bursts, concurrency, input and output length distributions, max context, modalities, streaming, priority and tenant mix, online vs batch, and accepted latency, throughput, goodput, quality, availability, memory and cost. Optimize the tail, not one average request.
2. **Bind the exact stack**: model revision or digest, tokenizer and template, pre- and post-processing, adapters, dtype and quantization, engine and version, kernels and compiler, container, API schema, generation defaults, accelerator type and count, memory, interconnect, CPU, RAM, storage, network, driver and runtime.
3. **Baseline** with production-like traffic on a fixed candidate: explicit warm-up, cold start measured separately, errors, timeouts and rejections recorded, not just successes.
4. **Measure the whole path**: client and network, admission and queue, tokenization, model load, prefill, decode, retrieval or tools, post-processing, streaming. Generative serving: end-to-end latency, time to first token, time per output token, completion, tokens and requests per second, goodput within SLO, as percentiles per request class and concurrency. Resources: GPU utilization, memory and bandwidth, CPU, RAM, transfers, KV-cache use, evictions, preemption, batch occupancy, queues, prefix lengths, speculative acceptance, power, cost, with client and server clocks correlated. High GPU utilization alone does not mean useful service.
5. **Tune one bottleneck** using [tuning-levers.md](references/tuning-levers.md) (scheduling and batching, prefix caching, quantization and kernels, parallelism, speculative decoding, memory estimate).
6. **Engineer production behavior**: health and readiness, model load and warm-up, startup and shutdown, cancellation and deadlines, stream disconnects, retries and idempotency, backpressure and rate limits, fairness, autoscaling signals with stabilization, draining, replicas and recovery, so retries or autoscaling never exceed GPU, provider or downstream capacity. Multi-model or adapter serving: bound residency, load and unload, fragmentation and noisy neighbors; validate model selection metadata; fallbacks keep schema, safety and quality or fail explicitly.
7. **Compare and release.** Test each candidate against the same immutable model, workload, hardware and quality set with repeated trials and uncertainty; run unit and contract tests, load, stress, spike and soak, memory-leak and recovery checks, keeping OOM, rejection and timeout evidence. A microbenchmark is not service capacity. Roll out the exact image, model and config progressively with abort and rollback; monitor request mix, queue, TTFT, decode latency, goodput, errors and OOM, cache and preemption, utilization, cost and delayed quality. Retune when model, engine, driver, hardware, traffic or quality targets change; settings copied from another model or engine version are not validated.

## Hand off

Never claim an optimization from a theoretical calculation or one benchmark alone. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-load-stress-testing](../ds-load-stress-testing/SKILL.md), [ds-token-context-inference-cost-control](../ds-token-context-inference-cost-control/SKILL.md).
