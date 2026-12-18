---
name: ds-cost-resource-optimization
description: Reduce cloud and compute cost from measured, allocated spend without breaking SLOs. Use for cost reviews or rightsizing.
---

# Cost and Resource Optimization

Cut technology cost from measured, allocated spend while holding SLOs, security, recovery and model quality, and count only savings you can verify.

Apply [the shared baseline](../_shared/BASELINE.md) first. Keep evidence privacy-safe and changes inside the authorized scope and blast radius.

## Steps

1. **Build a comparable baseline.** Read [checks.md](references/checks.md). Define platform, accounts and environments, services and shared resources, window, currency and exchange rule, price version, taxes, credits, support, discounts, amortized commitments and allocation method, and reconcile the total to the billing or ledger source. Map cost to an accountable product, team, environment, tenant or workload by tags or a documented rule, keeping unallocated and shared cost visible (an allocation is not causality).
2. **Compute unit cost** against business and technical demand (requests, jobs, users, records, bytes, tokens, training runs, successful outcomes) with numerator, denominator and exclusions, separating rate changes, usage, volume mix, one-time cost and allocation changes so nothing is counted twice.
3. **Find opportunities from evidence**: idle, orphaned and duplicate resources; utilization distributions and peaks; reserved vs requested capacity; schedules and autoscaling bounds; storage class, retention and snapshots; query scans; caches; network and egress; observability volume; licenses and provider APIs, over a window covering seasonality, batch peaks, failover and growth. Average CPU alone is not a rightsizing case. ML adds experiment and notebook lifetime, training and preprocessing compute, GPU memory and utilization, checkpoint retention, feature and index storage and rebuilds, batch size, queueing, tokens, throughput, provider calls and fallback use.
4. **Compare options**: rightsizing, scheduling non-production, elasticity, bin packing, managed or serverless, tiering and deletion, compression, query and layout changes, caching, batching, locality, architecture. Keep redundancy, headroom, startup time, quotas and recovery intact. Spot capacity and commitments are separate risk decisions; smaller or quantized models need accepted accuracy, latency, safety and compatibility evidence.
5. **Prioritize by verified net value and risk.** Per option: baseline, mechanism, gross and net savings, implementation and migration cost, time to value, confidence, dependencies, reversibility, effort, sustainability effect and risks to SLOs, security, privacy, recovery and quality, all against one baseline with interacting options marked. Define guardrails and rollback triggers first. Budgets and alerts inform; they throttle critical work only under an accepted admission policy, and caps need an owner, visible failure behavior and an emergency override.
6. **Change safely** through versioned config or IaC; preview exact targets before stopping, deleting, shortening retention, reducing replicas, moving data or buying commitments; keep required data, backups, audit and recovery. A recommendation engine grants no authority to change or purchase.
7. **Verify realized value**: before and after resources and functional, latency, error, availability, recovery, security and quality guardrails, accounting for billing delay, demand and mix, partial rollout, credits, exchange rates and other releases, against a control or normalized baseline with uncertainty. Confirm removed resources stay gone, lifecycle policies run, cost did not move elsewhere and nobody is compensating with manual toil. Report recurring and one-time realized savings apart from forecasts, and feed unit costs, owners and budgets into dashboards and project logic.

## Hand off

Never claim savings realized from an estimate or a successful command. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-capacity-scaling](../ds-capacity-scaling/SKILL.md), [ds-observability-slos](../ds-observability-slos/SKILL.md).
