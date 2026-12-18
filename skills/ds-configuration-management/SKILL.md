---
name: ds-configuration-management
description: Define, implement or repair typed and reproducible runtime configuration for backend and data science products. Use for environment/file/CLI precedence, validation, secret references, feature flags, startup/reload behavior and model/data/prompt setting identity. Preserve native tooling and accepted policy, redact sensitive values and test source combinations. Do not treat configuration work as permission to change business rules, rotate credentials, provision infrastructure or deploy.
---

# Configuration Management

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Do not infer business acceptance from existing code or from a proposed technical default.

## Establish the configuration contract

1. Inventory setting consumers and sources: code defaults, files, environment, command line, secret providers and remote flags as applicable. Record current names/aliases, types/units, required/optional status, safe defaults, allowed ranges and cross-field rules. Separate deployment wiring, secrets and accepted business/model policy. Missing consequential policy stays a decision, not a fabricated default.
2. Define an explicit precedence and merge contract per source/field, including absent, empty, null, false, zero, nested values, list replacement and legacy aliases. Do not use truthiness to discard a valid false/zero/empty value. Unknown-key and alias-conflict treatment must be deliberate. Keep project source behavior unless a requested correction justifies change; inspect the installed settings-library version rather than assuming its defaults.
3. Load at an intentional startup/composition boundary into an immutable or controlled snapshot. Validate types, units, ranges and cross-field constraints before creating external clients or accepting work. Avoid hidden import-time environment reads and repeated per-request parsing. Use existing schema tooling, including Pydantic Settings when already appropriate; a simple typed loader can be sufficient.
4. Read [configuration-checks.md](references/configuration-checks.md). Keep secret material out of source, examples, repr/errors/logs and effective-configuration dumps. Commit placeholders and secret references only. Validate untrusted config without executing code or unsafe deserialization, and constrain configurable paths/URLs/tools through accepted trust rules.
5. Specify restart-only versus reloadable settings, validation-before-activation, atomic snapshot replacement, in-flight work behavior and rollback. Do not add hot reload, remote feature infrastructure or new credential-rotation machinery without a requirement. Record provenance and a safe configuration identity; exclude secret values and avoid exposing low-entropy secrets through plain hashes. Track secret version references where available.
6. For an authorized implementation, change the focused loading/validation path and document a sanitized example/schema. Test precedence collisions, missing versus explicit values, invalid/cross-field values, aliases/unknown keys, redaction and isolation from the real process environment. For DS, preserve effective model/preprocessing/prompt/data settings for reproducibility without recording confidential payloads.

Use [configuration-record.md](assets/configuration-record.md) for the effective contract and evidence. Keep feature flags subject to authorization and accepted logic; a flag must not silently bypass required CI/security/quality checks.

## Hand off

Assert observable behavior, boundaries and failure paths; preserve existing tests.

A written workflow or local pass does not establish remote CI success, operational readiness or deployment authorization.

Do not deploy, rotate real credentials, train/download models or provision infrastructure merely to apply this skill.

Record the result in [the record template](assets/configuration-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
