# Resilience engineering record

- System, rule/NFR IDs, owners, critical flows, state and failure domains:
- Accepted availability/consistency/recovery/degradation, workload and candidate/config/data identity:

| Failure mode / scope | Detection and invariant | Timeout/retry/isolation/degradation | Recovery and reconciliation | Verification evidence |
|---|---|---|---|---|

## Amplification and state

Record deadline budget, layered retries, queues/concurrency, circuit states, redundancy correlation, quorum/fencing/lag, failover, DS/model fallbacks and recovery surge controls.

## Handoff

Add the shared handoff fields from `skills/_shared/RECORD.md`.
