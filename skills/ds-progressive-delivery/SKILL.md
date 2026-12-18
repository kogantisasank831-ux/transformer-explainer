---
name: ds-progressive-delivery
description: Design, implement, or execute authorized progressive delivery for backend and data science releases. Use for canary, blue-green, shadow, cohort, feature-flag, or traffic-weighted exposure; baseline and candidate comparison; readiness and warm-up; automated analysis; promotion, pause and abort gates; tenant fairness; model quality; and staged recovery. Preserve immutable candidate identity and do not treat a small sample or incomplete telemetry as proof of safety.
---

# Progressive Delivery

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Derive authorization from the user's current request, prior session authorization, and applicable environment policy; do not ask again when it is already established.

## Define the release hypothesis

1. Bind the baseline and candidate to immutable artifact, configuration, schema, data or model identities and one target environment. State the behavior or risk the progressive rollout tests, the eligible population, expected effect, protected invariants, maximum exposure, owner and authority. A canary is a risk-limiting release step rather than an unplanned production experiment.
2. Read [the progressive-delivery checks](references/checks.md). Choose canary, blue-green, shadow, cohort or feature-flag delivery from the service's state, traffic control, rollback compatibility, capacity and decision needs. Define routing ownership, session stickiness, background work, queues and asynchronous side effects. Prevent one request or workflow from switching versions mid-operation where that breaks consistency.
3. Establish a comparable baseline. Control region, zone, node pool, tenant mix, request or token distribution, cache and warm state, time window, dependency path, retries and autoscaling effects. When randomization is impossible, label confounding factors and avoid causal claims the design cannot support.

## Set exposure and analysis gates

Define initial replica or traffic count, step sizes, dwell and warm-up periods, maximum duration, minimum events or work, and promotion, pause and abort criteria before rollout. Use per-journey error and timeout rates, latency distributions, saturation and queues, dependency impact, correctness and data invariants, security and tenant isolation, cost, and business outcomes appropriate to the release.

Treat small samples, rare failures, delayed events and multiple comparisons carefully. Use confidence intervals, sequential analysis or accepted platform methods where statistical inference is required. Practical guardrails and hard integrity failures can stop a rollout immediately even before a statistical threshold. Missing, stale or biased telemetry blocks automatic promotion.

For DS or ML releases, bind model, tokenizer, prompt or template, guardrail, feature schema, retrieval index, inference runtime and precision. Compare quality, safety, fallback, drift, fairness and cost across representative input groups while also enforcing service gates. Protect GPU warm-up and memory, batching, queueing and provider limits.

## Control traffic and side effects

Verify candidate readiness and capacity before exposure. For blue-green, validate the inactive environment and switching mechanism, data and session compatibility, and capacity to switch back. For canary, verify traffic weights, replica distribution and cohort stickiness. For shadow, ensure duplicated requests cannot create user-visible writes, external calls, notifications, billing, training contamination or data retention outside accepted policy.

Coordinate database and event compatibility, scheduled jobs, consumers, caches, feature flags and background workers. A small HTTP traffic percentage does not limit impact if all jobs, messages or writes still reach the candidate. Avoid double-processing and define idempotency and reconciliation.

Advance one step only after the defined dwell, sample and gates pass. Record actual rather than configured traffic or cohort exposure, candidate and baseline counts, metric queries and windows, analysis result, actor and timestamp. Keep automatic promotion permissions bounded and support pause and manual review.

## Abort, recover, and complete

On an abort condition, stop further exposure, preserve evidence, remove or drain candidate traffic safely, stop candidate-only workers or jobs, and reconcile in-flight work and side effects. Choose rollback, roll-forward, feature disablement or data and model recovery from compatibility evidence. Verify the baseline still has capacity and remains compatible.

After full promotion, run exact-target post-rollout verification and observe the accepted stabilization window. Confirm old capacity and routes are retired only after rollback needs, sessions, queues, jobs and data compatibility are addressed. Record the final digest, exposure history, analysis limitations, aborted steps, recovery, residual risk and monitoring owner. A completed traffic shift without invariant and identity checks is not a verified release.

## Hand off

Never claim deployment, rollout, rollback, recovery, compatibility, or effective state from a plan or command alone.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
