# CD pipeline record

- Service, rule/NFR IDs, owners, source revision, and immutable artifact or image digest:
- Environments/accounts/clusters, config/schema/data/model/infra identities, promotion policy, and deployment authority:

| Stage / environment | Preconditions and protection | Mutation / rollout step | Health and business gates | Abort / recovery / evidence |
|---|---|---|---|---|

## Compatibility and progression

Record database/event/data/model compatibility, migrations/backfills, rollout strategy, traffic/cohorts, capacity, warm-up/readiness/drain, telemetry populations/windows, missing-signal behavior, concurrency, and previous-release viability.

## Handoff

Add the shared handoff fields from `skills/_shared/RECORD.md`.
