---
name: ds-dependency-management
description: Assess, add, update or remove project dependencies for backend and data science code with explicit compatibility, provenance and reproducibility evidence. Use for manifest/lock drift, transitive conflicts, runtime or GPU stacks, optional extras and bounded upgrades. Preserve project tooling, separate library ranges from application deployment locks, and verify real install/build/test evidence. Do not replace supply-chain security audits, licensing reviews, wholesale modernization or deployment.
---

# Dependency Management

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Do not infer business acceptance from existing code or from a proposed technical default.

## Establish the dependency boundary

1. Identify the target package/component, existing package manager and supported interpreter/OS/architecture. Read manifests, constraints/lockfiles, build backend, optional/dev groups, imports, container/system packages and CI install commands. Compare declared intent, resolved graph and installed environment as separate evidence. A developer environment is not automatically a clean deployment specification.
2. Define the requested change and its consumer impact. Prefer the smallest compatible correction or justified addition/removal; inspect the dependency's actual role before replacing it. Distinguish reusable-library compatibility ranges from application exact resolutions and platform-specific locks. Preserve existing native tooling and lock format; do not impose a different manager or add speculative ML dependencies.
3. Read [dependency-checks.md](references/dependency-checks.md). Confirm version-sensitive APIs, support/deprecations and compatibility from official package/framework documentation, release metadata and available resolver evidence. Treat latest, safe, supported, license-compatible and reproducible as different claims. Never invent a version, artifact hash, vulnerability assessment or lockfile entry.
4. Resolve and regenerate through the supported tool in an isolated environment when possible. Review direct/transitive changes, markers/extras, indexes/sources, build dependencies and platform wheels. Avoid freezing a contaminated global environment, manually guessing a transitive lock, disabling certificate/hash checks, or escalating dependency ranges indiscriminately to silence the resolver. Preserve unrelated changes.
5. Verify clean install or locked sync, dependency consistency, package build/import and relevant behavioral tests for the supported matrix. Distinguish successful resolution from actual installation and from runtime/API/model compatibility. Run local package code only in an appropriate isolated environment; adding a dependency is not permission to run its arbitrary setup or download large models on the host.
6. If network/packages/platform hardware are unavailable, make only sound manifest/source changes within scope, record unresolved resolution/installation checks and leave deployment eligibility blocked where required. Do not label a hand-edited constraint a verified lock. Record migration/API adaptations, rollback to compatible manifests plus artifacts and any persisted-format implications.

Use [dependency-record.md](assets/dependency-record.md) for substantive changes. Route known security or license concerns to the applicable specialist workflow, checking availability first; dependency hygiene alone does not establish a clean supply chain or legal compliance.

## Hand off

Assert observable behavior, boundaries and failure paths; preserve existing tests.

A written workflow or local pass does not establish remote CI success, operational readiness or deployment authorization.

Do not deploy, rotate real credentials, train/download models or provision infrastructure merely to apply this skill.

Record the result in [the record template](assets/dependency-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
