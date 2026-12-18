---
name: ds-identity-access-security
description: Secure authentication, sessions and tokens, and enforce authorization and tenant isolation on every access path. Use for login, tokens, roles or multi-tenancy.
---

# Identity and Access Security

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| authentication | Login, sessions, tokens, credential recovery, logout | [references/authentication.md](references/authentication.md) |
| authorization | Permissions, roles, object ownership, tenant isolation | [references/authorization.md](references/authorization.md) |

## Hand off

Use meaningful pytest checks for Python and native tools elsewhere, with synthetic identities/data, independent expected outcomes, controlled clocks/dependencies and owned-resource cleanup.

Redact secrets and sensitive records from examples/reports. Do not deploy, alter real identities/permissions, rotate live credentials, contact unrelated hosts or publish findings to others merely to apply this workflow. Review/tests-only requests do not authorize silent product remediation.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-application-security](../ds-application-security/SKILL.md), [ds-secrets-cryptography](../ds-secrets-cryptography/SKILL.md).
