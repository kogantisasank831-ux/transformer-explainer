---
name: ds-infrastructure-as-code
description: Design, implement, or review infrastructure as code for backend and data science systems. Use for provider and module structure, environment separation, remote state and locking, variables and outputs, imports, drift, plan review, policy checks, resource replacement, secrets, network and identity boundaries, databases, queues, storage, compute, GPUs, and recovery. Treat validation, plan, apply, and effective cloud state as separate evidence.
---

# Infrastructure as Code

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Establish desired and current state

1. Identify accounts, subscriptions or projects, regions, environments, resource owners, data classification, network and identity boundaries, availability and recovery requirements, quotas, cost constraints, and existing resources. Read authoritative provider inventory and state before claiming ownership. Directory names or old configuration do not prove effective infrastructure.
2. Read [the IaC checks](references/checks.md). Select the repository's existing IaC language and version-compatible providers and modules. Define the root-module boundary, reusable modules, inputs, outputs, resource addresses, naming and tagging, environment composition, and provider aliases. Keep production and non-production blast radii and state credentials separate.
3. Capture unmanaged or manually managed resources explicitly. Import only after writing or generating reviewed configuration and confirming the exact remote identity and resource address. Never create a second object when the intent is to adopt an existing one, and never remove state merely to hide drift.

## Protect state and secrets

Use a remote state backend with encryption, narrow access, versioning or backups, audit, and locking supported by the chosen tool. Treat state and plan files as sensitive because providers can store identifiers and secret values even when outputs are marked sensitive. Do not commit state, plans, credentials, or secret-bearing variable files. Test state recovery and document ownership.

Preserve locking for write operations. Force-unlock only an identified stale lock created by the same operation after confirming no writer remains and recording the lock ID and owner. Avoid shared mutable workspaces or backends that let unrelated environments overwrite one another.

Reference secrets from an accepted secret manager or deployment boundary rather than embedding values in source. Use least-privilege deployment identities, short-lived federation where supported, and explicit provider and account selection. Sensitive values hidden from console output may still exist in state.

## Produce a reviewable plan

Format and validate configuration, resolve provider and module versions, and run native static, policy, security, and module tests appropriate to the change. Generate the plan from the exact revision, lockfile, variables, workspace or backend, and identity intended for apply. Preserve a machine-readable or saved plan securely when the tool supports applying that exact plan.

Review every create, update, delete, replacement, data movement, downtime, permission, exposure, quota, and cost effect. Inspect computed or unknown values and lifecycle suppressions rather than approving only resource counts. Confirm dependent application, database migration, DNS or certificate, backup, observability, and recovery sequencing. Plan success does not prove apply success or effective policy.

For DS/ML infrastructure, include data locality and access, object or vector stores, training versus serving networks, GPU or accelerator type and quota, driver/runtime compatibility, autoscaling boundaries, model and artifact stores, notebooks, scheduled compute, idle shutdown, and cost controls only where applicable.

## Manage change and drift safely

Choose additive, replacement, import, move or rename, or removal strategies deliberately. Use declarative move and refactor features where available to preserve resource identity. For destructive or stateful changes, define backup and restore evidence, dependency order, maintenance impact, rollback or forward-recovery path, and authorized owner. Infrastructure rollback is often another plan rather than an automatic reversal.

Detect drift with a read-only refresh or plan under an authorized identity. Classify intentional emergency changes, provider-computed differences, stale state, and unauthorized drift; reconcile through accepted configuration or an approved exception. Actual apply, destroy, force-unlock, import, state surgery, and production credential use require explicit scope and authorization. After apply, verify effective resources, connectivity, identity, policy, health, cost tags, and state consistency rather than relying on the plan alone.

## Hand off

This workflow does not itself authorize package or image publication, infrastructure apply, credential changes, protected-setting changes, deployment, production traffic, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
