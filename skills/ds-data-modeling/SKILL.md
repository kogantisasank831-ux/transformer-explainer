---
name: ds-data-modeling
description: Design or evolve conceptual, logical, and physical data models for backend and data science products from accepted project logic. Use for entity grain, identifiers, tenancy, relationships, constraints, lifecycle, analytical facts, feature tables, and event schemas. Produce an implementation-ready model and bounded schema checks without silently executing migrations.
---

# Data Modeling

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Derive the model from accepted behavior

1. Read accepted workflows, states, invariants, and access patterns before choosing tables or documents. Identify the authoritative source and grain of each entity, event, or analytical row. Record writers, consumers, transactions, expected cardinality, and sourced workload constraints. Resolve domain ambiguity before dependent schema decisions.
2. Read [the modeling checks](references/checks.md). Define stable identity, tenant/ownership boundary, required versus optional attributes, types/units, relationships, cardinality, and lifecycle. Distinguish business, surrogate, and idempotency keys. State uniqueness scope and null semantics. A globally unique object ID does not authorize access.
3. Map invariants to the strongest appropriate boundary: primary/unique keys, not-null/check constraints, tenant-aware foreign keys, application validation, or transaction/concurrency control. Identify multi-row and temporal rules a row check cannot enforce. Ensure tenant-scoped references cannot link across tenants. Database integrity does not replace authorization.
4. Choose logical normalization and physical layout from actual update/access patterns and supported database behavior. For denormalization, identify canonical fact, synchronization, allowed staleness, and repair. Specify update/delete actions, history, retention, holds, and compatibility. Do not choose cascading deletion for convenience or add indexes/partitions without workload evidence.
5. Define event time, processing/availability time, timezone, units, precision, currency, validity intervals, and corrections where relevant. For analytics/ML, add fact/dimension grain, provenance, point-in-time feature availability, leakage-safe joins, and dataset/model version links. Document vector indexes as derived data with rebuild and deletion contracts.

## Produce and validate a coding handoff

Create a relationship diagram when useful, data dictionary, rule-to-constraint map, and valid/invalid examples. Use the selected engine in an isolated test database if implementation is requested. Verify duplicate/null semantics, tenant cross-links, invalid states, orphan references, delete behavior, and valid journeys. Enable database enforcement explicitly. Substitute engines and sequential tests do not prove production compatibility, isolation, locking, or performance.

Describe API/event compatibility and a safe migration/backfill/recovery outline, but do not execute a live migration without authority. Keep unresolved transition, lifecycle, and performance decisions visible and link the accepted model from project logic.

## Hand off

This workflow does not itself authorize deployment, migration, live probing, risk acceptance, or certification.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
