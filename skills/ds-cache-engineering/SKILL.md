---
name: ds-cache-engineering
description: Design, implement, or review cache behavior for backend and data science products. Use for cache-aside, key design, invalidation, TTLs, freshness, stampede protection, negative caching, eviction, serialization, distributed caches, and semantic or inference caches. Preserve authorization and define bounded inconsistency from an authoritative source.
---

# Cache Engineering

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the cache contract

1. Identify the authoritative source, cached value and schema, readers/writers, accepted freshness/staleness, consistency point, miss behavior, availability policy, sensitivity, expected cardinality, size, access distribution, and owner. Caching is a product consistency decision, not only a latency optimization. Do not infer TTLs or stale-on-error behavior.
2. Read [the cache checks](references/checks.md). Choose cache-aside, read-through, write-through, write-behind, refresh-ahead, local memoization, CDN/HTTP caching, or materialized results based on failure and consistency needs. Write-behind introduces data durability/recovery responsibilities; do not use it merely to hide slow writes.
3. Design deterministic keys containing every dimension that changes the result: tenant/subject or policy scope, resource identity, locale, representation/schema version, query/filter/sort, feature flags, model/prompt/retriever/config versions, and relevant authorization context. Hash long or sensitive components safely while retaining collision-resistant identity and diagnosability. Never use a shared cached response as proof of authorization.

## Control freshness and invalidation

Define write ordering and failure behavior between source and cache. For cache-aside writes, update the authoritative source then invalidate or version the key, handling concurrent reads and delayed invalidation explicitly. Define TTL, jitter, explicit invalidation, versioned namespaces, negative-cache duration, and mass-expiry behavior from accepted freshness requirements. Pub/sub invalidation can be missed; provide TTL or reconciliation where required.

Prevent stampedes with single-flight/request coalescing, bounded locks/leases with owner tokens, early refresh, jitter, or stale-while-revalidate only when stale service is accepted. Bound waiters and source fallbacks. Avoid unowned lock deletion and permanent poisoned entries. Decide fail-open, fail-closed, or bypass per data class; sessions, authorization, rate limits, and privacy-sensitive data need separate threat analysis.

## Bound memory and representation

Estimate key/value overhead, working set, TTL distribution, max memory, eviction policy, hot keys, fragmentation, compression cost, and serialization compatibility. Treat eviction as a normal miss unless the cache is incorrectly carrying authoritative state. Validate deserialization of untrusted bytes and avoid executable formats. Redact keys and values in logs/metrics.

For DS systems, include feature/event availability, dataset/model version, preprocessing, prompt/tool policy, retriever/index revision, and output schema. Semantic caches require tenant and policy isolation plus a quality oracle; similarity can return a plausible but incorrect answer. Do not cache nondeterministic or safety-sensitive outputs without accepted reuse semantics.

## Verify correctness under failure

Test hit, miss, update, invalidate, expiry, eviction, concurrent miss, cache outage/timeout, partial write, stale entry, schema upgrade, tenant/policy changes, negative result, and source failure. Use a fake only for local orchestration; verify atomic operations, expiry, eviction, and failure modes against the supported cache. Measure hit ratio alongside source load, tail latency, staleness, errors, memory, evictions, and hot keys; a high hit ratio alone does not prove value.

## Hand off

This workflow does not itself authorize production migration, deployment, data repair, traffic replay, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
