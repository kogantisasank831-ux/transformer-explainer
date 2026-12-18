---
name: ds-runbooks-operational-handover
description: Write runbooks an on-call engineer can follow cold, and hand a service to its operators. Use before go-live or team handover.
---

# Runbooks and Operational Handover

Write runbooks an operator can follow cold, prove them by execution, and hand a service to a team that can actually run it.

Apply [the shared baseline](../_shared/BASELINE.md) first. Keep evidence privacy-safe and changes inside the authorized scope.

## Steps

1. **Start from a concrete trigger.** Read [checks.md](references/checks.md). Name the alert, request, failure, maintenance task or recovery condition; record operator, system and environment, owner, prerequisites, access level, expected time, dependencies, risk, and when the runbook must not be used. Link architecture, SLOs, dashboards, logs, deploy and recovery records instead of copying them; pin compatible app, schema, model and tool versions; reference secrets, never paste them.
2. **Open with identity and context checks**, then read-only inspection and previews before any mutation. Commands are copy-safe, quote variables, mark placeholders, avoid destructive defaults and state expected output; none depend on the operator's implicit shell or cluster context.
3. **Make decisions and stops executable.** Numbered steps with one action and one verification each. Each branch names the observation, threshold or invariant that selects it. Set max attempts, time bounds, concurrency, rate, scope and abort conditions; mark steps that need extra authorization, a second operator, customer communication or security or privacy escalation.
4. **Make mutations safe**: exact target, precondition, backup or checkpoint, expected change, verification, failure handling, rollback or roll-forward, cleanup. Make re-runs safe, or explain why not and how to detect partial completion. Preserve evidence before deleting, restarting or repairing.
5. **Cover what applies**: start, stop, deploy, rollback, certificate or key rotation, capacity, dependency loss, backlog, database and cache, scheduled jobs, data freshness, failed partitions, replay, DR; for ML also model and feature identity, checkpoints, corpus and index, GPU or provider quotas, quality and safety checks, fallback compatibility, bad-output containment.
6. **Validate by cold read**: someone other than the author executes it in an isolated, staging, simulated or authorized environment, checking prerequisites, access, links, commands, outputs, branches, stops, recovery and cleanup; record substitutions and untestable production-only steps. Exercise high-risk and frequent procedures on a risk-based cadence; track owner, last review, last successful exercise, versions and next review; revisit after code, infra, schema, model, dependency, ownership or incident changes, with automated link and contact checks.
7. **Transfer ownership.** Inventory purpose and users, owners and escalation, architecture and dependencies, environments and access, SLOs and alerts, dashboards, releases and recovery, backups, data and model lineage, recurring tasks, capacity and cost, vendors, security and privacy duties, known risks and open actions. Run knowledge sessions, paired operations, shadow and reverse-shadow on-call; give safe access first and remove superseded access after acceptance; exercise alert triage, release recovery, dependency failure and one data or model workflow. Handover is ready only when coverage, trained people, access, exercised procedures, on-call, escalation and residual-risk ownership are in place and both accountable owners accept. Documents existing is not the same as the team being able to operate.

## Hand off

A document review alone never proves a runbook works or a handover is complete. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-observability-slos](../ds-observability-slos/SKILL.md), [ds-incident-response-postmortems](../ds-incident-response-postmortems/SKILL.md).
