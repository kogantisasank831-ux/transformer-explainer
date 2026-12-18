# Observability record

- Component, rule IDs, owners, environment, source/candidate/config and telemetry stack versions:
- Operational questions, critical journeys, privacy classification, retention and access owners:

| Question / journey | Signal and source | Schema / dimensions / correlation | Pipeline / sampling / retention | Validation evidence |
|---|---|---|---|---|

## Pipeline and failure behavior

Record collectors/processors/exporters, buffering, backpressure, retries/drops, telemetry health, cardinality, cost, redaction, sensitive-data tests, DS or GPU signals if applicable, and application behavior during telemetry loss.

## Handoff

Add the shared handoff fields from `skills/_shared/RECORD.md`.
