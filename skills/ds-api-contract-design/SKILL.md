---
name: ds-api-contract-design
description: "Design API, event, job and file contracts: schemas, errors, idempotency, versioning and consumer compatibility. Use before implementing an interface."
---

# API and Contract Design

Make interfaces explicit enough that producers, consumers and tests can be built independently, keeping accepted business meaning and existing consumers intact.

Apply [the shared baseline](../_shared/BASELINE.md) first. Never turn undocumented current behavior into an accepted rule; leave cancellation authority, expiry, payload equivalence, retention, fallback and other user-visible defaults open unless sources settle them.

## Steps

1. **Frame it.** Separate observed behavior, accepted intent, authorized technical choices, proposals and open policy. Identify caller identity and tenant, resource ownership, authoritative state, side effects, and sync vs async completion. Keep the existing stack unless requirements justify change.
2. **Specify each applicable interface** (endpoints, commands, events, job submit and status, files, model inference, agent tools) after reading [contract-checks.md](references/contract-checks.md). Each gets a stable contract ID linked to rule IDs, with operation, caller authority, preconditions, validated inputs, output and error schema, postconditions, side effects, timing and version.
3. **Define fields precisely**: types, required vs optional vs null, units and time zones, ID formats, enum and transition rules, size and range limits, extra-field behavior. Unknown numeric limits stay pending.
4. **Authorize every path**: authentication plus per-resource and per-tenant authorization on list, read, download, status and retry. Never trust a client-supplied owner or model output as authority.
5. **Define errors**: categories, transport mapping, safe messages, retryability, correlation IDs; application errors distinct from transport failures; no secrets or sensitive records in examples.
6. **Cover hard semantics** where relevant: pagination, filter and sort stability; optimistic concurrency preconditions; lost responses. For jobs and external effects, separate receipt, durable acceptance, execution, completion and delivery, and define idempotency scope, payload comparison, window, conflicts, retries, cancellation races, replay and unknown outcomes (or link the open decision). For streaming: framing, order, partial output, final status, disconnects, bounded buffering and errors after headers are sent. Never promise snapshot pagination or exactly-once without a mechanism.
7. **Add DS and integration constraints only where they apply.** Model interfaces: feature names, order, types, shape, missing and NaN meaning, units, preprocessing, model and config versions, batch limits, output schema, lineage; distinguish calibrated probability, score, heuristic confidence, abstention and error (schema-valid is not accurate). RAG: evidence and citation identity, source version, permission scope, insufficient-evidence behavior. Tools: arguments, user authority and side-effect limits enforced outside prompts. Uploads, webhooks, events: content and signature validation, replay, dedup, ordering, delivery assumptions.
8. **Check compatibility.** Compare old and new producer and consumer behavior (stricter validation, defaults, enum growth, error changes, model and schema coupling), classify breaks, and plan coexistence, deprecation and migration without inventing dates.
9. **Define test cases**: positive, malformed, unauthorized, boundary, duplicate and concurrent, timeout, recovery; carry the CI and smoke gates into the handoff without claiming anything ran.
10. **Deliver** with [contract-baseline.md](assets/contract-baseline.md): full schemas in the project's format when asked, validated with available tools (fragments labeled). Check version-specific features against current official docs. When docs are in scope, update contract files and link revisions and accepted decisions from `PROJECT_LOGIC.md`.

## Hand off

Give coding and testing the logic and schema revisions, contract and rule IDs, examples, expected failures, consumer migration and blockers. This skill does not implement handlers, trigger live side effects, change data or deploy. Add the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-implementation-planning](../ds-implementation-planning/SKILL.md), [ds-test-implementation](../ds-test-implementation/SKILL.md).
