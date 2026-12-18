---
name: ds-backup-disaster-recovery
description: Design and prove backups, restores and disaster recovery against accepted RPO and RTO. Use for backup setup, restore drills or DR plans.
---

# Backup and Disaster Recovery

Make critical data and services recoverable within accepted RPO and RTO, and prove it by restoring, not by scheduling backups.

Apply [the shared baseline](../_shared/BASELINE.md) first. Keep tests privacy-safe and any deliberate fault inside the authorized environment, duration and blast radius.

## Steps

1. **Inventory what must be recoverable**: databases, object and file stores, queues and logs, config and secrets, identity and certificates, infrastructure and DNS, schemas and migrations, source and artifacts, models and tokenizers, feature definitions, training snapshots, corpora and indexes, checkpoints, scheduler state, external dependencies. Record owner, criticality, size, change rate, location, retention and rebuild source.
2. **Record accepted objectives.** Read [checks.md](references/checks.md). Per process and data set: RPO, RTO and restoration priority, with measurement start and end. Never take them from tool defaults. Data-loss tolerance, backup frequency, restore time and full service recovery are four different things.
3. **Map dependencies and order.** A database without identity, keys, network, schema, app artifact, config, queues, object data or DNS may not bring the service back. Note third-party recovery limits, quotas, region availability, and the people and access paths needed during a disaster.
4. **Make consistent, protected copies.** Pick full, incremental, log, point-in-time, snapshot, export, replication or rebuild-from-source per consistency need, coordinating writes, transactions, manifests and checkpoints so related data forms one recoverable point (crash-consistent is not application-consistent). Encrypt in transit and at rest and prove keys and identity can be recovered independently; least privilege, separate backup and restore roles, audit, deletion and ransomware protection, immutable copies and an off-account, off-region or offline boundary when required. Replication is not backup. Define schedule, retention, legal hold, lifecycle tiers, locations, checksums or manifest, catalog, monitoring and failure owner; backups keep the source's classification, residency and deletion rules. For ML keep a compatible artifact set and decide what is backed up vs rebuilt, with measured rebuild time.
5. **Prove restore.** Regularly restore a chosen backup into an isolated target with the documented runbook and recovery identity. Check catalog and checksum, decryption, schema and version compatibility, counts, referential and domain invariants, point-in-time boundary, startup, critical reads and writes, journeys, jobs and model or index behavior. Measure actual data loss against RPO and elapsed recovery against RTO, including access, provisioning, download, replay, migrations, validation, traffic shift and backlog. Record manual steps; sanitize the environment without deleting evidence. Avoid production data in tests unless authorized.
6. **Design DR** (backup and restore, pilot light, warm standby, active-passive, multi-site) from objectives, consistency, complexity and cost, covering alternate infrastructure, capacity and quotas, replication lag, identity and secrets, certificates, DNS, observability, artifacts and config drift. A "warm" label is not readiness.
7. **Write and exercise the runbook**: declaration authority, split-brain prevention, fencing the old primary, establishing the recovery point, restore or promote, start dependencies, validate invariants, shift traffic, reconcile queues and external effects, communicate. Failback is its own risky migration. Exercise components and full scenarios (primary lost, credentials or key path lost, latest backup corrupt, regional control-plane outage, dependency failure) at an authorized cadence, and update capacity, automation and runbooks from what fails.

## Hand off

Backup configuration, green scheduled jobs and untested replicas prove copies exist, not that recovery works. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-runbooks-operational-handover](../ds-runbooks-operational-handover/SKILL.md), [ds-resilience-engineering](../ds-resilience-engineering/SKILL.md).
