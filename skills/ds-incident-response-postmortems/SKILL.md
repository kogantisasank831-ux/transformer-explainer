---
name: ds-incident-response-postmortems
description: Coordinate evidence-based incident response and create actionable postmortems for backend and data science systems. Use for declaration, impact and severity assessment, command roles, containment, mitigation, stakeholder communication, recovery validation, timelines, contributing conditions, learning, and corrective-action closure. Cover operational, security, data, model, retrieval, and accelerator incidents without inventing impact or treating temporary symptom relief as recovery.
---

# Incident Response and Postmortems

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep evidence privacy-safe, preserve normal failures, and keep mutations within the explicitly authorized environment, resources, duration, and blast radius.

## Prepare and declare from impact

1. Read [the incident checks](references/checks.md). Identify the detection source, observed customer or business impact, affected services and tenants, data or security exposure, start-time bounds, current change and dependency context, and confidence. Keep facts, reports, assumptions and hypotheses visibly separate. Use accepted severity and escalation policy; do not infer severity from alert count or internal metric color alone.
2. Decide whether to declare or associate an incident, name the incident commander and alternates, and establish operations, communications and scribe roles proportionate to scope. Use one authoritative incident record and communication channel. Record every material decision, action, actor, timestamp, expected result and observed result so concurrent responders do not repeat or conflict.
3. Page the owning and dependent teams through the accepted route. Bring security, privacy, legal, safety, vendor or executive owners in when the observed boundary requires them. Do not expose credentials, personal data, exploit details or confidential customer information in broad channels.

## Stabilize before diagnosing perfectly

Protect human safety, data integrity, security and irreversible business effects first. Stop ongoing harmful writes or outputs, isolate affected paths, shed or redirect load, disable a feature, roll back a compatible change, fail over, or enter an explicit degraded mode when evidence and authority support it. Prefer reversible bounded actions. Confirm the exact target before every mutation and keep an independent abort or recovery path.

Work from a shared hypothesis list with evidence for and against each item. Correlate user reports, changes, logs, metrics, traces, data checks and dependency status. Change one interpretable factor where practical and verify the expected effect. Preserve forensic evidence and chain of custody for security incidents. Never destroy evidence merely to restore a host.

For data and ML systems, check source freshness and completeness, feature or label versions, schema and lineage, model/tokenizer/runtime identity, retrieval corpus and index state, provider or GPU capacity, safety filters, thresholds, fallback behavior and delayed quality signals. Contain bad predictions, stale features, unsafe generated output or corrupt publications without silently substituting a lower-quality model or old data outside the accepted contract.

## Communicate and verify recovery

Publish concise updates at the accepted cadence with confirmed impact, affected scope, current mitigation, user workaround, known unknowns, next checkpoint and owner. Keep public or customer statements with the authorized communications owner. Correct earlier statements explicitly when evidence changes.

Define recovery criteria before closure. Verify critical user journeys, authorization and data invariants, freshness and quality, dependency health, backlog and retry effects, capacity and monitoring from the affected population. Observe for an accepted stability window and reconcile partial or duplicate work. Temporary metric improvement or process restart does not prove recovery. The authorized incident commander records mitigation, recovery, end-time bounds, remaining risk, follow-up owner and whether heightened monitoring continues.

## Learn without rewriting the evidence

Create a postmortem when policy or impact requires it. Reconstruct a timestamped timeline from preserved sources and mark uncertain times. State impact with its population and measurement boundary, detection path, response and recovery. Analyze trigger, contributing technical and organizational conditions, latent weaknesses, safeguards that worked, safeguards that failed, and where detection, diagnosis, coordination or communication added delay. Avoid blame and an unsupported single root cause.

Create corrective actions that change a system, control, test, alert, runbook, ownership or decision. Give each action a measurable outcome, priority, owner, due date, dependencies and closure evidence. Separate recurrence prevention, impact reduction, faster detection, faster mitigation and response-process improvements. Track accepted risk and declined actions explicitly. A merged ticket or completed document is not closure until the intended control is verified.

Measure response timings only with defined boundaries such as occurrence estimate, detection, declaration, engagement, mitigation, recovery and closure. Review incident and action trends for repeated conditions while respecting confidentiality. Feed accepted lessons into requirements, architecture, tests, observability, SLOs, runbooks, training and project logic.

## Hand off

Never claim an incident resolved, a corrective action closed, a handover complete, savings realized, frontend quality achieved, or accessibility conformance from a document, tool score, estimate, or successful command alone.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
