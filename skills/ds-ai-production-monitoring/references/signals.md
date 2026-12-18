# Signal catalog

Read in steps 4–6 of SKILL.md; pick only the sections that apply.

## Service and pipeline health
Volume, concurrency, admission, queue time, end-to-end and stage latency, first-token and generation latency, success, error, timeout, cancel, rejection, rate-limit, retries, fallback, availability. CPU, GPU, memory, worker and queue saturation, model load, cache, token throughput, dependency health, spend. Segment by endpoint, operation, model, candidate, tenant class and workload, without sensitive high-cardinality IDs.
Pipelines: source availability, schema and domain violations, missingness, freshness, lag, volume, duplicates and replays, point-in-time correctness, publication completeness; batch partition and manifest identity.
Telemetry SLIs: expected event volume, ingestion delay, loss, schema validity, join coverage; heartbeats or expected-count checks on critical paths.

## Behavior and outcomes
Structured-output validity, semantic and domain validation failures, refusals, abstentions, fallbacks, calibration where meaningful, prediction distributions, uncertainty, slice performance, user correction and escalation. Delayed labels joined by event time and a maturation window; track coverage, censoring, label delay and revisions; backfill metrics without rewriting the original prediction record.

## RAG
Ingestion and index freshness, zero and low-result rates, score and source distributions, ACL-filter behavior, sampled relevant-source recall, answerability, claim support, citation correctness and accessibility, abstention.

## Agents
Terminal outcome, step and tool-call distributions, loops, budget exhaustion, authorization denials, approvals, partial side effects, reconciliation, human handoffs.

## Feedback and human review
Record provenance, selection bias, privacy, abuse resistance and deduplication; a thumbs-up population is not representative. Route high-impact samples to trained reviewers with a versioned rubric; measure agreement and escalation.

## Model judges
Pin judge model, prompt and rubric; protect sensitive content; calibrate against human or deterministic labels; track disagreement and drift; treat output as an estimate. Never the only oracle for permissions, money, safety incidents or other deterministic facts.

## Drift detectors
Per detector: versioned baseline, population or slice, statistic, window, minimum sample, missing-data rule, seasonality, multiple-comparison policy, threshold source. Tell apart data drift, concept drift, model, prompt or config change, corpus change, traffic mix, provider change and instrumentation defects. Aggregate drift does not prove quality loss; a stable aggregate can hide a failing slice.

## Safety and security
Sensitive-data detections, blocked vs committed tool effects, cross-tenant or ACL violations, prompt-injection indicators, suspicious retrieval sources, canary access, harmful-content categories, refusals, override and error paths. Keep telemetry from becoming an exfiltration store. Fairness monitoring needs accepted groups, lawful data, enough samples and outcome definitions; an unmeasured attribute is not parity.

## Runbooks to keep
Provider or model degradation, bad data or features, poisoned or stale corpus, agent or tool abuse, cost runaway, telemetry outage, delayed-label regression.
