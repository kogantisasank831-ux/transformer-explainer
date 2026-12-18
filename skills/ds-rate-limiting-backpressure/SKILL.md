---
name: ds-rate-limiting-backpressure
description: Design, implement, or review rate limiting and backpressure for backend and data science systems. Use for quotas, burst control, concurrency limits, token or cost budgets, bounded queues, load shedding, HTTP throttling, retry guidance, distributed limiters, tenant fairness, and upstream pressure propagation. Define trusted identities, enforcement boundaries, and failure behavior from accepted policy.
---

# Rate Limiting and Backpressure

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the admission contract

1. Name the protected resource, enforcement point, trusted subject identity, tenant or plan, operation, unit of cost, limit window, burst allowance, concurrency cap, scope, policy owner, and accepted behavior when exhausted. Limits may count requests, bytes, records, tokens, GPU-seconds, jobs, outstanding work, or weighted compute. Do not trust a caller-supplied tenant or cost label without authenticated derivation.
2. Read [the limiting checks](references/checks.md). Distinguish business quota, abuse control, dependency protection, concurrency control, and overload shedding; they can require different algorithms and responses. Define exemptions, administrative overrides, priorities, and emergency bypasses with narrow authorization and audit.
3. Choose an algorithm and store from the required semantics: token bucket for sustained rate with bounded bursts, leaky or paced admission for smoothing, fixed or sliding windows for quota accounting, and semaphores or weighted concurrency for scarce in-flight work. State precision, boundary effects, clock assumptions, atomicity, distribution, replication, and failure mode. A per-process counter is not a global limit across replicas.

## Enforce and communicate decisions

Enforce at every path that can consume the protected resource, including asynchronous submission and internal fan-out. Bind keys to authenticated identities and normalize operation/cost consistently. Use atomic updates, bounded key cardinality, expiry, and privacy-safe identifiers. Prevent hot limiter keys and avoid making the limiter a single unprotected dependency.

For HTTP request throttling, use `429 Too Many Requests` when the client exceeded an applicable rate limit and provide `Retry-After` when the recovery time is known and safe to expose. Treat current IETF `RateLimit` fields as evolving interoperability guidance and verify the deployed gateway/client versions; clients must not use advisory headers to bypass server enforcement. Use accepted service-unavailable semantics when the service itself cannot accept work rather than mislabeling every overload as a client quota violation.

Define responses for synchronous rejection, deferred acceptance, queue admission, partial/degraded service, and priority shedding. Return stable machine-readable errors and correlation without revealing another tenant's usage or sensitive policy details. Apply equivalent contracts to jobs, events, streams, inference endpoints, training submissions, and tool calls.

## Propagate bounded pressure

Set queue item/byte limits, maximum age, worker concurrency, pool bounds, deadlines, cancellation, and admission before expensive work. Propagate pressure upstream through reduced demand, paused consumption, credits, bounded blocking, or explicit rejection. Avoid unbounded queues, hidden in-memory buffers, and retry loops that convert rejection into an amplified storm.

Define retry eligibility, attempt and time budgets, exponential backoff with jitter, `Retry-After` handling, idempotency, and circuit or load-shedding interaction. Preserve fairness across tenants and priority classes during bursts. Specify limiter-store or metric failure as accepted fail-open, fail-closed, local fallback, or degraded cap, including the security, availability, and cost tradeoff.

## Verify overload behavior

Test below-limit, sustained-limit, burst, boundary rollover, concurrent admission, distributed replicas, clock skew, hot keys, weighted costs, tenant fairness, priority, quota reset, override authorization, limiter failure, queue full/expiry, cancellation, retries, and recovery. Assert accepted/rejected work and protected-resource usage, not only status codes. Use representative authorized load and distinguish simulated, staging, and deployed enforcement.

## Hand off

This workflow does not itself authorize production traffic generation, scaling changes, quota changes, infrastructure purchase, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
