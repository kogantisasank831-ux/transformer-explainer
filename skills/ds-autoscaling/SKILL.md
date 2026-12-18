---
name: ds-autoscaling
description: Design, implement, or review autoscaling for backend and data science workloads. Use for horizontal, vertical, queue-driven, event-driven, scheduled, and accelerator scaling; metric contracts; minimum and maximum capacity; stabilization; warm-up; readiness; draining; stale metrics; scale-to-zero; and dependency constraints. Validate control-loop behavior without assuming configured policy equals effective capacity.
---

# Autoscaling

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the control objective

1. Name the workload, scaling resource, accepted demand and service objectives, capacity unit, minimum redundancy, maximum safe capacity, cost boundary, and failure behavior. Determine whether horizontal, vertical, queue or event driven, scheduled, predictive, or a combined controller fits the resource. Keep capacity planning and architecture decisions linked but separate.
2. Read [the autoscaling checks](references/checks.md). Define each metric's producer, unit, aggregation, labels, sampling and reporting delay, freshness, missing-data behavior, target, tolerance, and relationship to demand or saturation. Prefer a leading demand signal such as queue age or outstanding work when CPU is a lagging or misleading proxy. Avoid high-cardinality or caller-controlled labels.
3. Derive minimum, maximum, and target utilization from measured per-unit capacity, startup time, failure reserve, downstream ceilings, and workload bursts. A high replica maximum does not create database connections, IPs, quota, GPUs, or regional capacity. Set controller ownership so horizontal and vertical policies do not fight over the same signal.

## Specify scale-up and scale-down behavior

Define evaluation interval, scale-up and scale-down rates, stabilization or cooldown windows, step sizes, tolerance, and maximum change per period. Scale-up must account for metric delay, scheduling, image or model pull, initialization, compilation, cache warming, readiness, and traffic ramp. Readiness must represent ability to serve the scaled workload, not merely a live process.

Scale-down must protect in-flight requests, leases, partitions, queued jobs, checkpoints, caches, and stateful ownership. Define drain, deregistration, termination grace, disruption budgets, checkpoint or handoff, and stale-worker fencing where applicable. Long jobs and GPU workers may need queue-aware admission and safe completion rather than abrupt replica reduction.

Specify behavior for stale, missing, partial, reset, or contradictory metrics; idle and zero traffic; metric backend outage; controller outage; resource pending; unschedulable replicas; quota exhaustion; and dependency saturation. Accept fail-open, fail-closed, hold-last-value, or fallback behavior explicitly. For scale-to-zero, prove an external signal can activate the first unit and account for cold-start latency.

## Verify the loop safely

Review generated manifests or policies against the deployed platform version and effective permissions. Exercise synthetic metric traces and an authorized representative workload through rise, sustained demand, fall, oscillation, metric loss, startup failure, dependency ceiling, and drain. Observe desired, scheduled, ready, serving, and terminating capacity separately, plus queue age, service gates, cost, and downstream effects.

Start with bounded environments and safe maxima. Record overshoot, undershoot, time to useful capacity, flapping, backlog drain, and return to reserve. Production rollout or live scaling changes require separate authorization and rollback controls. A valid configuration or successful local simulation is not evidence that the deployed control loop works.

## Hand off

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
