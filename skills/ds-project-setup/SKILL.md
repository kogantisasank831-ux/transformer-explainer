---
name: ds-project-setup
description: "Scaffold a project: package layout, tooling, pytest and CI test jobs, without inventing domain behavior. Use when starting a repo; pair with new_service.py."
---

# Project Setup

Create a small runnable base whose real checks support the accepted scope. Produce actual files and keep the project's existing conventions.

Apply [the shared baseline](../_shared/BASELINE.md) first. For a new service, run `python skills/tools/new_service.py <name>` to get the standard layout ([SERVICE_LAYOUT.md](../../docs/SERVICE_LAYOUT.md)), then tailor it with the steps below.

## Steps

1. **Inspect first.** Read `PROJECT_LOGIC.md`, accepted requirements, design and NFRs, the testing policy and the current repo (manifests, tests, CI). Identify target component, delivery mode and constraints. Keep user edits and existing packaging, language, lockfiles and layout; never overwrite a populated project or run repo scripts unread. An ordinary backend does not automatically need a model, vector store, queue, Docker or Kubernetes.
2. **Check `G1_SRS_LOGIC` before adding domain behavior.** If G1 is missing or blocked, a requested neutral scaffold may include layout, config and startup, tooling and a CI skeleton, but no inferred domain decisions, fabricated schemas, fake success endpoints, placeholder predictions or tests that bless an unanswered rule. Accepted domain examples need G1 to pass or to permit that exact slice.
3. **Choose tools.** For new Python, pick supported runtime, build and dependency tools that fit the requirements and lock reproducibly with them (never hand-write a lockfile). Check current official docs before relying on version-specific config.
4. **Create only needed files** after reading [setup-checks.md](references/setup-checks.md): package and import boundaries, declared runtime and dev deps, config validation, a secret-free example config, ignore rules. Domain code stays independent of framework, storage and model adapters. Python: typed public boundaries, schema validation (Pydantic where it fits), explicit errors, context-managed resources, redacted logging; no speculative abstractions.
5. **Write real tests.** Deterministic pytest cases for behavior that exists (startup, CLI, config or schema). No `assert True`, fake endpoints or stubs to make CI green. Register markers actually used and separate unit, integration and deployed smoke. Required suites must collect and run cases, and keep nonzero failures.
6. **Wire CI.** Local commands plus CI test jobs where a CI platform is in scope: clean reproducible install, least permissions, correct working directory. Never use continue-on-error, unconditional deploys, suppressed exit codes or misleading path filters; prove required suites ran. Deploy jobs only if in scope, depending on successful candidate checks and an immutable artifact; required-status settings are verified separately from YAML. Smoke checks only for real surfaces, with missing URLs, credentials and targets marked pending. DS: light data, schema and inference contract checks by default; heavy, GPU or evaluation profiles optional; no training, large downloads, paid providers or secrets in unit tests.
7. **Verify.** Run import, build, CLI or service and pytest checks for the files created, plus available YAML or schema validation; record commands, results, skips and limits. Static workflow validation does not prove CI or smoke passed. If tools or network block a run, keep the scaffold and report "not run" with next steps.

## Hand off

Give project-specific setup, run and test commands, config needs, extension points, changed files and remaining decisions; record with [setup-record.md](assets/setup-record.md) plus the [shared handoff fields](../_shared/RECORD.md). Claim local readiness only as far as verified; do not add unrelated features, push, deploy or claim production readiness.

Usually next: [ds-production-coding-practices](../ds-production-coding-practices/SKILL.md), [ds-ci-cd-pipelines](../ds-ci-cd-pipelines/SKILL.md).
