---
name: ds-versioning-compatibility
description: Version APIs, events, schemas and packages so old and new versions work together during change. Use for breaking or cross-version changes.
---

# Versioning and Compatibility

Version every independently consumed contract with a published compatibility promise, and prove the supported version matrix works.

Apply [the shared baseline](../_shared/BASELINE.md) first. Take authorization from the user's current request, earlier session authorization and environment policy; do not ask again when it is established.

## Steps

1. **Inventory surfaces** consumed independently: packages and binaries, APIs and clients, events, database and file schemas, config, CLI, saved state and checkpoints, deploy artifacts, models, tokenizers, features, prompts, guardrails, indexes, output formats. Record owners, consumers, how they are discovered and current support commitments.
2. **Define the promise first.** Read [checks.md](references/checks.md). Write each surface's public contract before choosing SemVer, calendar versions, schema versions, digests, revisions or hashes; a version means something only with published compatibility and comparison rules.
3. **Name the compatibility type and direction.** Source, binary, wire, behavioral, data, operational or semantic; and old client with new server, new client with old server, old reader with new data, new reader with old data, producer vs consumer, checkpoint resume, rollback. Never say "backward compatible" without actors and versions.
4. **Classify and encode each change** with [surfaces.md](references/surfaces.md) (packages, HTTP and RPC, events and stored data, config and state, DS and ML sets).
5. **Deprecate deliberately.** Supported versions, maintenance level, security-fix policy, end-of-life date or criteria, notice channels, telemetry, migration guide, coexistence period, owner, exception process. Warnings are actionable, non-sensitive and rate-limited. "No consumer found in the repo" is not grounds for removal. Adapters, dual read or write, translators and shims need an owner, observability and retirement criteria; no permanent hidden forks. Breaking changes document behavior, replacement, data transformation, rollout order, rollback boundary and consumer validation.
6. **Prove the matrix.** Executable contract and migration tests across supported producer, consumer, client, server, data and artifact versions: unknown and missing fields, old and new defaults, enum additions, mixed-version rollouts, replay, upgrade and allowed downgrade, rollback, persisted state, error messages, using real serializers, engines or generated clients. Install built packages against supported runtimes; verify mixed versions during service deploys; for DS compare output schema, quality and safety gates, features and checkpoint or cache compatibility. List unsupported combinations; current-with-current passing proves nothing about the rest.
7. **Publish** version, digest and compatibility metadata with the artifact, and update logic, release notes, migration guides and the deprecation register. Compiling or parsing successfully is not compatibility.

## Hand off

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-api-contract-design](../ds-api-contract-design/SKILL.md), [ds-release-execution](../ds-release-execution/SKILL.md).
