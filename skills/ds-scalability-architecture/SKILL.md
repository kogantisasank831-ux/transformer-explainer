---
name: ds-scalability-architecture
description: Design or review scalable architecture for backend and data science systems from accepted workload and quality requirements. Use for scale-up versus scale-out decisions, partitioning, replication, state ownership, hot-key control, asynchronous boundaries, regional topology, accelerator scheduling, shared dependencies, and incremental scale evolution. Preserve consistency, tenant isolation, and failure behavior while removing measured constraints.
---

# Scalability Architecture

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Map the scaling boundary

1. Start from accepted workload shapes, growth scenarios, latency and throughput objectives, consistency, availability, recovery, residency, tenant-isolation, and cost requirements. Name the scale question and horizon. If these are unresolved, record the decision gap rather than selecting a fashionable topology.
2. Read [the scalability checks](references/checks.md). Trace request, event, job, and data flows through every synchronous and asynchronous dependency. For each component record state ownership, read/write and compute intensity, partition key, data locality, fan-out, queue or pool, cache, connection budget, failure domain, and current measured constraint.
3. Separate control-plane and data-plane work, online and offline paths, and training or indexing from serving where applicable. Identify serialized coordinators, global locks, shared databases, metadata stores, brokers, object stores, external quotas, and human workflows that can cap the system after stateless replicas are added.

## Compare scale strategies

Compare vertical scaling, horizontal replication, functional decomposition, partitioning or sharding, read replicas, caching, batching, asynchronous work, precomputation, data locality, and demand shaping. For each candidate state how capacity changes, which bottleneck moves, consistency and ordering effects, availability and blast radius, rebalancing behavior, operational complexity, migration cost, and rollback or roll-forward path. Microservices alone are not a scalability result.

Design explicit ownership and routing for partitioned state. Choose stable keys that preserve tenant isolation and expected access locality; model skew, hot tenants or keys, cross-partition operations, resharding, placement, replica lag, failover, and stale routing. Avoid unbounded fan-out and scatter-gather on latency-sensitive paths. Keep correctness constraints enforceable after partitioning.

For DS/ML systems, account for dataset and feature locality, object-store and metadata limits, training/serving separation, model or index sharding and replication, batch formation, GPU/accelerator scheduling, host-to-device transfer, collective communication, checkpoint size, vector-store partitions, model loading, and scarce-resource fairness. Do not impose these concerns on a backend-only system.

## Design degradation and evolution

Use bounded queues, admission control, backpressure, load shedding, timeouts, retry budgets, and degraded modes so overload does not cascade. Define behavior when a shard, region, dependency, control plane, or metric source is unavailable. Preserve security and tenant boundaries during failover and rebalancing.

Produce a current-to-target evolution in reversible slices. Include data movement, dual-read/write or shadowing only when justified, compatibility, observability, capacity gates, correctness reconciliation, and ownership. Validate each claimed scale property with representative load, skew, failure, and recovery scenarios. Architecture review can establish a defensible design; only executed evidence establishes realized scalability.

## Hand off

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
