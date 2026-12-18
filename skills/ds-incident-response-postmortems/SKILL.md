---
name: ds-incident-response-postmortems
description: Coordinate a live incident from user impact and run a blameless postmortem with tracked actions. Use during or after an incident.
---

# Incident Response and Postmortems

Coordinate a live incident from user impact to verified recovery, then learn from it without rewriting the evidence.

Apply [the shared baseline](../_shared/BASELINE.md) first. Keep evidence privacy-safe and every mutation inside the authorized scope and blast radius.

## Steps

1. **Assess from impact.** Read [checks.md](references/checks.md). Record detection source, observed customer or business impact, affected services and tenants, data or security exposure, start-time bounds, recent changes and dependency state, and confidence, keeping facts, reports, assumptions and hypotheses apart. Severity follows the accepted policy, not alert count or dashboard color.
2. **Declare and organize.** Name the incident commander and alternates, and operations, communications and scribe roles sized to the incident. One incident record and one channel; log every decision and action with actor, time, expected and observed result. Page owning and dependent teams through the accepted route; bring in security, privacy, legal, safety, vendor or executive owners when the boundary requires. Keep credentials, personal data, exploit details and customer secrets out of broad channels.
3. **Stabilize before perfect diagnosis.** Protect safety, data integrity, security and irreversible effects first: stop harmful writes or outputs, isolate paths, shed or redirect load, disable a feature, roll back a compatible change, fail over or enter an explicit degraded mode, preferring reversible bounded actions. Confirm the exact target before each mutation and keep an abort path.
4. **Diagnose with a shared hypothesis list**, evidence for and against each, correlating reports, changes, logs, metrics, traces, data checks and dependency status; change one interpretable factor at a time and verify the effect. Preserve forensic evidence and chain of custody for security incidents. For data and ML check freshness and completeness, feature and label versions, schema and lineage, model and runtime identity, corpus and index state, provider or GPU capacity, safety filters, thresholds, fallback and delayed quality; contain bad predictions or output without quietly switching to an older model or data outside the contract.
5. **Communicate** at the accepted cadence: confirmed impact, scope, mitigation, workaround, known unknowns, next checkpoint and owner. External statements go through the communications owner; correct earlier statements explicitly.
6. **Verify recovery** against criteria set beforehand: critical journeys, authorization and data invariants, freshness and quality, dependencies, backlog and retry effects, capacity and monitoring, from the affected population, over an accepted stability window, with partial or duplicate work reconciled. A metric blip or restart is not recovery. The commander records mitigation, recovery, end-time bounds, remaining risk, follow-up owner and any heightened monitoring.
7. **Run the postmortem** when policy or impact requires, using [postmortem.md](references/postmortem.md).

## Hand off

Never call an incident resolved or an action closed from a document or a successful command alone. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-runbooks-operational-handover](../ds-runbooks-operational-handover/SKILL.md), [ds-debugging-root-cause-analysis](../ds-debugging-root-cause-analysis/SKILL.md).
