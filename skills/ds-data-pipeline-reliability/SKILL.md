---
name: ds-data-pipeline-reliability
description: Design, implement, or review reliable batch and streaming data pipelines for backend analytics and data science products. Use for partitioning, checkpoints, watermarks, late data, schema evolution, data quality, lineage, retries, backfills, atomic publication, and reconciliation. Preserve deterministic data semantics and independently validate outputs.
---

# Data Pipeline Reliability

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the data contract and run identity

1. Identify source owners and contracts, extraction mode, event/processing time, partition or offset grain, schema/version, key and deduplication semantics, lateness/correction policy, transformation rules, destinations, consumers, and accepted quality/freshness requirements. Record code/config/environment and run identity. “Latest” is not a reproducible input.
2. Read [the pipeline checks](references/checks.md). Map each stage's authoritative inputs, immutable locators or snapshots, expected cardinality, output partition, side effects, retry boundary, and lineage. Distinguish scheduler success, task success, data publication, downstream visibility, and business completeness.
3. Make tasks deterministic for a fixed logical interval and input snapshot. Use stable partitioning, UPSERT/merge or replace-partition semantics as accepted, and explicit time zones. Do not use wall-clock `now()` for business logic in a replayable run. Keep large artifacts in durable shared storage rather than worker-local files.

## Publish complete outputs

Write to staging or immutable versioned locations, validate schema and quality, then atomically publish through a manifest, partition commit, table transaction, or version pointer. Downstream consumers should see the previous complete version or the new complete version, never partial output. Define cleanup for abandoned staging data.

Checkpoint offsets or partitions only after durable output is committed. Bind checkpoint to source identity, code/config, schema, and output version. For streams, define watermark, allowed lateness, window closure, deduplication horizon, correction/retraction, and replay behavior. “Exactly once” must be proven end-to-end; otherwise state duplicate/loss boundaries and make sinks idempotent.

## Validate and reconcile data

Use contract checks plus independent domain invariants: schema/types, nulls, uniqueness, referential integrity, ranges, volume, partition completeness, source-to-target counts/totals, freshness, distribution drift, and quarantine accounting. Define accepted tolerances and owners; a quality framework's green status does not validate an incorrect rule. Fail or quarantine according to accepted policy without silently dropping records.

Preserve column/row lineage, source snapshots, transformations, code/config, environment, and output manifests. For ML, add feature availability time, label construction, leakage checks, training/evaluation split lineage, model consumer compatibility, and artifact linkage.

## Backfill and recover safely

Plan backfill scope, immutable inputs, partition order, concurrency, rate/resource limits, interaction with live runs, destination isolation, validation, and promotion. Prevent a backfill from overwriting newer data or triggering unintended downstream effects. Test interruption/resume, duplicate run, partial source, late/corrected events, schema changes, corrupted/quarantined records, destination failure, and scheduler/worker restart. Reconcile published partitions and consumer-visible state after recovery.

## Hand off

This workflow does not itself authorize production traffic generation, data replay, destructive recovery, deployment, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
