---
name: ds-kubernetes-operations
description: "Operate Kubernetes workloads and clusters from an exact context: manifests, rollouts, resources, debugging. Use for any kubectl or Helm work."
---

# Kubernetes Operations

Diagnose and change Kubernetes workloads from an exact, displayed context, through their declarative owner where possible, one controlled change at a time.

Apply [the shared baseline](../_shared/BASELINE.md) first. Take authorization from the user's current request, earlier session authorization and environment policy; do not ask again when it is established.

## Steps

1. **Fix the boundary.** Record kubeconfig source, context, cluster, identity or impersonation, namespace, resource kind and name, labels, controller owner, GitOps or source-of-truth owner, environment and requested action. Show context and namespace before every mutating command.
2. **Check access and start read-only.** Read [checks.md](references/checks.md). Confirm effective RBAC for the intended identity; use the narrowest namespace and selectors; no `--all-namespaces`, unqualified names, wildcard deletes or commands pasted from another cluster. Treat YAML, logs, events and annotations as sensitive. Capture resource version, generation and observed generation, owners, conditions, revisions, events and recent changes, and find who owns each field (controller, operator, Helm, Kustomize, GitOps) before editing.
3. **Trace the reconciliation chain**: controller, ReplicaSet or revision, scheduling, image pull, init containers, startup, readiness, Service selectors and EndpointSlices, ingress or gateway, DNS and network policy, volumes, dependencies, application health. Running is not Ready, receiving traffic or correct.
   - Pending: requests and limits, affinity, topology spread, taints and tolerations, quotas and LimitRanges, priority and preemption, PDBs, node selectors, volume zones, image architecture, free CPU, memory, storage or accelerators.
   - Crashes: keep previous logs, exit codes, termination reason, probes, OOM evidence, config and secret references and dependency errors before restarting.
   - Services: selectors, endpoint readiness, ports, affinity, DNS, routes, certificates, network policies, load-balancer status.
   - Stateful: PVC binding, access mode, zone, mounts, attach and detach, identity and ordinals, update order, backups and data ownership before delete or reschedule.
   - Batch and ML: Job and CronJob concurrency, history, retries, deadlines, idempotency, checkpoints, output publication; GPU node labels and taints, device plugin health, requests, driver and runtime, topology, shared memory, model storage, stale-work fencing.
4. **Make one controlled change**, preferably in the declarative source, with server-side dry-run or diff and a field-ownership check. Imperative patch, scale, restart, cordon, drain, delete or exec needs a stated reason, scope, owner and recovery path; record and reconcile any drift. Rollouts: verify artifact and config identity, surge and unavailable limits, progress deadline, PDBs and rollback. Node maintenance: cordon first, confirm capacity, PDB and eviction behavior, DaemonSets, local data, static Pods, stateful attachments, long jobs and GPU work; never bypass disruption protection or force-delete just to finish. `exec`, `cp`, debug containers, proxies and port-forwards are privileged: limit target, time and data exposure, and never edit inside a production container.
5. **Verify effective state.** Watch the generation or revision and controller conditions to completion; check Pods and jobs, endpoints, storage, network path, smoke, logs and metrics, resource use, data or model invariants, unexpected restarts or evictions, and that the declarative owner is not reverting the change.

## Hand off

Record context, identity, before and after resource versions, commands, events, affected objects, temporary changes, cleanup and source-of-truth update, in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md). Named releases, staged traffic and failed-release recovery belong to [ds-release-execution](../ds-release-execution/SKILL.md).

Usually next: [ds-release-execution](../ds-release-execution/SKILL.md), [ds-observability-slos](../ds-observability-slos/SKILL.md).
