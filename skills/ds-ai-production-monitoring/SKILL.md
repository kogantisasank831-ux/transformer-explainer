---
name: ds-ai-production-monitoring
description: "Monitor a deployed AI product: quality, drift, safety, cost and delayed outcomes tied to the exact deployed model and prompt. Use after an AI release."
---

# AI Production Monitoring

Monitor a deployed AI product so each signal supports a decision and an owner can act on it. Signals are tied to the exact deployed bundle; missing telemetry is an unknown, never "healthy".

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal, confidential, licensed and prompt- or model-sensitive data in telemetry and reports.

## Steps

1. **Define what monitoring must decide.** Read [checks.md](references/checks.md). Record user and business outcomes, populations in and out of scope, decision horizon, accepted service, quality, safety, security, privacy, fairness and cost objectives with each threshold's source and owner, ground-truth availability, alert recipients, response authority and the action each signal may trigger.
2. **Bind the deployed bundle**: source and image digest, config and flags, model and tokenizer, pre- and post-processing, prompt, examples and schema, corpus, index, embedding and reranker, agent graph, tools, policies and memory, data and feature versions, environment, cohort and release stage. Keep both requested and resolved provider model IDs; an alias alone cannot explain a change.
3. **Correlate one user outcome end to end** through gateway, backend, model calls, retrieval, tools, storage and external effects with privacy-safe IDs. Decide where sampling is allowed; never sample away safety, error, audit or billing events.
4. **Pick signals** from [signals.md](references/signals.md): service and pipeline health, telemetry SLIs, behavior and delayed outcomes, and RAG, agent, feedback, judge, safety and fairness sections only where they apply. Start from the release evaluation metrics, then add observable proxies and delayed outcomes; keep proxies apart from confirmed outcomes and show uncertainty for small samples. Confidence is not correctness; a healthy endpoint with stale features or a partial index is not a healthy product.
5. **Detect change without inventing incidents.** Every drift or anomaly detector has the fields listed in signals.md. Use domain constraints and outcome metrics alongside distribution tests, compare with release data and recent accepted operation, keep pre- and post-change cohorts during rollouts, and investigate causes before retraining, moving thresholds or accepting a new baseline.
6. **Turn signals into tested response.** Define warning, ticket, page, traffic pause, fallback, quarantine, rollback, credential revocation and incident conditions, combining impact, persistence and burn rate. Route each alert to an owner with candidate, evidence links and a runbook; define no-data and evaluator-failure behavior. A threshold without an owner and response is not a control. Automatic actions must be authorized, bounded, reversible where possible, damped against flapping and driven by trusted signals; generated content never triggers rollback, deletion or permission changes. Keep manual override and audit.
7. **Prove it works.** Test schemas, correlation, redaction and metric math with known events; inject safe synthetic failures and known-bad samples to exercise dashboards, alerts, delivery, escalation and recovery from the deployed candidate's real telemetry path. During releases watch immediate service signals and delayed quality windows by cohort, and keep fast model, prompt, index or workflow rollback. Keep the runbooks listed in signals.md.
8. **Govern feedback loops** into datasets, prompts, models, corpora and policies: quarantine suspected abuse, keep provenance, require review, prevent evaluation leakage. Revalidate monitors whenever model, prompt, schema, data, index, workflow, provider, price, traffic or objective changes.

## Hand off

Python code built from this baseline needs `pytest` tests tied to accepted rule IDs. Never claim monitoring coverage or production readiness from a dashboard, a document review or a local metric test alone; a local test does not prove the production collector or pager works.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-observability-slos](../ds-observability-slos/SKILL.md), [ds-incident-response-postmortems](../ds-incident-response-postmortems/SKILL.md).
