---
name: ds-application-api-security-testing
description: Plan, implement and execute scoped application/API security verification for backend and data science products in explicitly identified authorized environments. Use for authentication/permission negatives, input/sink handling, protocol errors, data disclosure and safe abuse cases from a threat model or accepted requirements. Prefer reproducible minimal proofs and bounded synthetic fixtures; identify actual tested boundaries. Do not scan unrelated hosts, perform destructive/live abuse by default or equate a green scanner with a complete penetration test.
---

# Application and API Security Testing

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Turn security rules into bounded checks

1. Identify the exact component/entry points, environment, allowed identities/data, permitted operations and meaningful security oracle. Existing authorization for isolated project testing is sufficient for routine bounded checks; don't invent new approval gates. Additional targets or destructive actions require actual scope, not assumptions based on a generic security-testing request.
2. Map accepted threat/rule paths to cases and preconditions: authentication/session failure, object/function/tenant permission, invalid/canonicalized input, safe database/path/process/URL handling, error/log disclosure and relevant resource limits. Prioritize actual exposure; don't run every scanner/payload family or invent protocol/status policy for unsupported routes.
3. Read [security-test-checks.md](references/security-test-checks.md). Use two synthetic authority scopes and independent expected outcomes. Exercise the real relevant handler/transport/adapter where available; label in-process, mocked/emulated and real dependencies. A body-only schema test does not prove transport, gateway, database or runtime security.
4. Implement a small reproducible suite or local harness with finite request/iteration/depth/time budgets, test-owned resources and cleanup. Use harmless sentinel data and controlled sinks; demonstrate the minimal violation without collecting real secrets or extracting unrelated data. Do not trigger actual emails/payments, credential stuffing, public scans, denial-of-service or destructive writes as routine verification.
5. Execute scoped cases and preserve failure status. Distinguish demonstrated violation, unavailable/inconclusive evidence and harness error; record sanitized request/response/effect evidence, source/runtime/config identities and preconditions. Triage scanner findings manually and record tool/version/scope if used. Do not evade controls or broaden targets merely to turn a hypothesis into a finding.
6. Report concrete findings, severity/confidence, affected rule/asset and focused remediation/regression tasks. A tests-only request retains normal failures and does not authorize product fixes, production probing, publishing or release sign-off. If a fix is explicitly included, verify it and affected legitimate behavior without weakening required negatives.

Use [security-test-record.md](assets/security-test-record.md). For DS/GenAI include relevant permission/output/tool boundaries using safe fixtures; comprehensive AI adversarial/model evaluation remains separate. Do not claim production exploitability, security certification or exhaustive coverage from a local suite.

## Hand off

Use meaningful pytest checks for Python and native tools elsewhere, with synthetic identities/data, independent expected outcomes, controlled clocks/dependencies and owned-resource cleanup.

Redact secrets and sensitive records from examples/reports. Do not deploy, alter real identities/permissions, rotate live credentials, contact unrelated hosts or publish findings to others merely to apply this workflow. Review/tests-only requests do not authorize silent product remediation.

Record the result in [the record template](assets/security-test-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
