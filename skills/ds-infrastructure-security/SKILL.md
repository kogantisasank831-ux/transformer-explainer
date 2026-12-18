---
name: ds-infrastructure-security
description: Review or implement scoped infrastructure security controls for backend and data science workloads. Use for cloud or IaC permissions, network exposure, storage, compute isolation, management surfaces, and drift. Separate desired-state evidence from effective deployed controls and keep changes within the named environment.
---

# Infrastructure Security

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Map effective exposure

1. Inventory the named accounts/projects, regions, clusters/hosts, assets, owners, and sensitive workloads. Read IaC, rendered plans, policy attachments, routes, ingress/egress, storage controls, and runtime manifests. Label each observation as source, plan, state export, or timestamped provider evidence. Desired configuration does not prove deployment.
2. Read [the infrastructure checks](references/checks.md). Trace public/client access through gateways, firewalls, routes, and service bindings to data or administrative actions. Trace human, service, CI, and workload identities through trust and resource policies. Evaluate effective combinations and inherited defaults rather than one file in isolation.
3. Prioritize concrete paths: resource, principal, action, reachable asset, preconditions, and impact. Cover management interfaces, metadata credentials, broad egress, public storage, unencrypted transport, shared runtime boundaries, and missing audit evidence where supported. Separate confirmed configuration weaknesses from unknown live reachability.
4. For authorized changes, define the smallest permission, network, storage, or runtime change; necessary legitimate flows; lockout prevention; rollout sequence; and recovery. Validate syntax and render or plan only after checking provider/backend side effects. Review replacement, deletion, unknown values, and privilege expansion. A plan or review is not apply authorization.
5. Reconcile drift without overwriting intentional unmanaged resources. Record evidence age, ownership, break-glass access, monitoring, and audit expectations. Redact state and plan values that may contain secrets.

## Apply the workload profile

For backend services, inspect application-to-database, queue, and object-store identities plus public and administrative separation. For DS workloads, additionally inspect notebooks, training workers, GPU hosts, model registries, dataset mounts, and external inference endpoints. A namespace or network rule alone does not prove tenant isolation.

## Validate controls

Use isolated fixtures and provider-native validation. Test required allowed flows and denied unauthorized flows with alternate identities and routes. Static scans cannot prove IAM evaluation, network reachability, or runtime enforcement; state the additional read-only or staged evidence needed. Keep any live checks strictly within explicitly authorized targets.

## Hand off

This workflow does not itself authorize deployment, migration, live probing, risk acceptance, or certification.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
