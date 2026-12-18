---
name: ds-privacy-data-protection
description: Assess or implement privacy and data lifecycle controls for backend and data science products. Use for data inventories, purpose minimization, retention and deletion, access or export workflows, logs, external processors, and derived ML or RAG data. Turn accepted privacy requirements into verifiable engineering behavior without inventing legal policy or claiming compliance.
---

# Privacy and Data Protection

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Trace the data lifecycle

1. Inventory data categories and subjects, sources, accepted purpose, sensitivity, identifiers, actors, and locations. Map collection, transformation, sharing, retention, and disposal across APIs, databases, caches, queues, exports, telemetry, backups, and processors. Prefer synthetic examples and label locations as observed, reported, or proposed.
2. Read [the privacy checks](references/checks.md). Establish accepted purpose, permitted uses, jurisdiction/contract scope, responsible owner, and retention/deletion rules with sources. Do not choose legal basis, consent wording, deadlines, or retention periods. Record open policy questions for the accountable owner.
3. Evaluate necessity field-by-field and flow-by-flow. Remove unnecessary collection, reduce precision, restrict joins, enforce purpose/tenant access, and limit logs where authorized. Hashed or tokenized identifiers may remain linkable; do not call data anonymous solely because names were removed.
4. Define verified-requester workflows for access, correction, export, and deletion: eligibility, scope, holds, idempotency, retries, partial completion, downstream acknowledgement, backup/restore handling, and completion evidence. A deleted primary row is not complete erasure if caches, logs, derived indexes, snapshots, or processors still retain the data.
5. Implement bounded lifecycle jobs through existing policy and storage conventions. Keep purpose/eligibility decisions separate from transport and persistence. Represent pending or failed downstream work explicitly and prevent replay/restore from silently reintroducing deleted data.

## Include DS and external processing when applicable

Trace training/evaluation snapshots, feature tables, vector indexes, embeddings, prompts, responses, experiment artifacts, models, and provider telemetry. Provider claims remain claims until verified. Removing a source record does not automatically remove embeddings or influence from trained models; route retraining, exclusion, restriction, or other treatment to accepted policy and measurable feasibility.

## Verify lifecycle boundaries

Use synthetic subjects to test allowed/denied requests, tenant isolation, holds, expiry, partial failure, retries, repeated requests, restore/replay, derived copies, and downstream acknowledgements. Check actual log/output redaction. Mocks prove orchestration only. Report the copies and processors covered and any that remain unverified.

## Hand off

This workflow does not itself authorize deployment, migration, live probing, risk acceptance, or certification.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
