---
name: ds-technical-documentation
description: Create, restructure, validate, and maintain technical documentation for backend and data science products. Use for audience and task analysis, tutorials, how-to guides, reference and explanation, README and onboarding, architecture and decisions, APIs and schemas, operations and troubleshooting, executable examples, docs-as-code, versioning, ownership, data and model documentation, link and snippet tests, and cold-reader validation.
---

# Technical Documentation

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Protect personal and confidential data and keep mutations within the explicitly authorized environment and scope.

## Design documentation around a reader's need

1. Read [the documentation checks](references/checks.md). Identify audiences, prior knowledge, tasks and decisions, supported product versions and environments, language, access and sensitivity, discovery path, owner and review trigger. Inspect existing documents and analytics or support evidence without assuming a missing page is the only problem.
2. Separate learning-oriented tutorials, goal-oriented how-to guides, precise reference and conceptual explanation. A page may link across types, but unclear purpose creates incomplete instructions and bloated reference. Define the canonical home for each fact and link instead of copying it into several guides.
3. Establish a documentation map covering quick start, installation/configuration, architecture and data flow, APIs/events/files, CLI or jobs, operations and recovery, security/privacy, troubleshooting, release/migration and contribution only as applicable. Preserve ADRs and project logic as authoritative decisions rather than rewriting rationale as current commands.

## Write from authoritative behavior

Verify every prerequisite, version, command, path, configuration key, default, permission, API field, example response, error and limitation against the exact source, schema, artifact or executed environment. Generate reference from contracts such as OpenAPI or configuration schemas where useful, but add human meaning, workflows, constraints and failure behavior. Generated output is not automatically accurate or usable.

Make tutorials safe, bounded and repeatable with a known starting state and visible outcome. Make how-to guides solve one real task with preconditions, alternatives and cleanup. Keep reference complete, consistent and searchable. Use explanation to connect design, tradeoffs and concepts without hiding required operational steps.

Use copy-safe examples with explicit placeholders and shell/language context. Never include credentials, personal data, internal hosts or unsafe destructive defaults. State side effects, cost, expected output, rollback and cleanup where material. Keep sample data small, licensed and privacy-safe.

For backend systems, document authentication and authorization, schemas, pagination, idempotency, errors, limits, async jobs, retries, versioning and examples as applicable. For DS/ML, document data and feature provenance, training and evaluation identities, model/tokenizer/runtime, intended and excluded use, metrics and limitations, inference contracts, prompts or retrieval configuration, safety controls, uncertainty, reproducibility and monitoring where present.

## Version and validate docs as product artifacts

Keep source with an explicit ownership and review workflow. Tie documentation to supported releases and make selectors, deprecation and migration paths clear. Mark stale, preview and unsupported material visibly. Avoid publishing internal-only operations or security details to a public surface.

Build documentation in CI and check local links, anchors, images, schemas and code fences. Execute commands and snippets in clean representative environments when feasible; compile or type-check examples and test API requests against a controlled implementation or contract. Check generated reference drift. Preserve ordinary failures rather than editing output to look successful.

Have a reader from the target audience perform a cold start or task using only the documentation. Record where they needed undocumented context, chose a wrong branch or could not recover. Automated link and spelling checks do not establish comprehension or task success.

Review after interface, configuration, schema, workflow, architecture, security, dependency, model/data, support-policy or incident changes. Track unanswered questions and known gaps with owners. Measure search failure, abandonment, feedback and support cases only with privacy-safe definitions. A page view does not prove usefulness, and a merged documentation change does not prove deployed behavior.

## Hand off

Never claim compatibility, product acceptance, causal impact, documentation completeness, license permission, or compliance from one tool result, scan, test environment, or document alone.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
