---
name: ds-service-decommissioning
description: "Retire a service and its data safely: find hidden consumers, stage shutdown, delete or archive data. Use when shutting something down."
---

# Service Decommissioning

Retire a service and its data without breaking hidden consumers, losing required records or leaving live credentials, infrastructure or charges behind.

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal, confidential, licensed and model-sensitive data.

## Steps

1. **Fix the boundary.** Read [checks.md](references/checks.md). Identify the service, endpoints, domains, versions, environments, accounts, owners, business capability, replacement or termination decision, authority, dates and rollback window, and whether the work is deprecation, traffic disablement, data retirement, infrastructure deletion, contract termination or full closure.
2. **Find every consumer and asset**: callers, APIs and events, scheduled and background jobs, databases and object stores, caches and queues, DNS and certificates, identity and network grants, secrets and keys, repos and artifacts, CI/CD and IaC, monitoring, backups and archives, vendors and licenses, budgets and support duties; for ML also pipelines, datasets, feature stores, registry entries, checkpoints, tokenizers, indexes, prompts, accelerators and downstream predictions. Use access logs, traces, billing, catalogs, code and config search, subscriptions and stakeholder confirmation over an accepted window. Missing telemetry is unknown, not zero use; list dormant, seasonal, manual and external consumers.
3. **Migrate before removing.** Define the future capability (replacement, manual process or explicit cessation) and map each consumer and dataset to migrate, retire or accepted exception. Verify the replacement's identity, authorization, semantics, ordering, errors, performance and data or model quality (for models: output schema, feature and label meaning, quality and safety gates, thresholds, fallback).
4. **Deprecate in stages.** Publish affected versions, migration steps, support dates and escalation; stop onboarding; update SDKs, examples, docs and catalogs. Progress through shadow or dual-read, migrate, read-only, reject new work, drain, disable with fast re-enable, observe, then delete. No dual writes without reconciliation and a named authority.
5. **Drain** requests, connections, queues, retries, workflows and schedules with completion and timeout rules; reconcile partial, duplicate and external effects; stop stale clients and retries recreating state. Keep an audited break-glass path only for the accepted period.
6. **Retain, transfer, delete.** Classify every record, object, log, backup, replica, cache, queue, feature value, snapshot, model and index by owner, purpose, legal hold, retention, export, deletion and rebuild needs. Prove required archives restore and remain readable (schemas, keys, code, docs) before deleting the source. Delete through every lifecycle path and record limits for immutable backups and third parties; revoke keys only when sanitization design and recovery duties allow; validate deletion at the right logical and media boundary. A row delete does not prove replicas, indexes, logs, caches, snapshots or provider copies are gone. Retained audit artifacts are access-restricted and kept out of serving, routing, fallback and retraining.
7. **Remove capability in dependency order.** Revoke service accounts, roles, tokens, secrets, keys, certificates, firewall rules, webhooks and vendor access; remove or update DNS, routes, load balancers, registries, pipelines, IaC and state, monitors, dashboards, runbooks, status pages, quotas, reservations and licenses. Use reviewed plans and exact contexts for destructive steps, and confirm re-enable steps still work before each irreversible point (a rollback relying on deleted keys is not viable).
8. **Verify closure.** No accepted traffic, jobs, subscriptions, errors, retries, orphan data, identities, infrastructure or charges remain; replacement journeys work; contracts and ownership records are closed; monitor through the observation period and record remaining third-party retention and exceptions.

## Hand off

A quiet dashboard alone does not prove decommissioning. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-release-execution](../ds-release-execution/SKILL.md), [ds-privacy-data-protection](../ds-privacy-data-protection/SKILL.md).
