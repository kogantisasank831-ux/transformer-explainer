---
name: ds-secure-code-review
description: Review a scoped backend or data science change for actionable security flaws by tracing untrusted inputs, identity/tenant authority, sensitive data and consequential effects through actual code/configuration. Use before merge or productionization for security-focused review with concrete evidence and proportionate remedies. Keep review-only scope read-only and distinguish observed weakness from exploitability hypotheses. Do not substitute a scanner/checklist for review, perform unauthorized live testing or claim an exhaustive audit.
---

# Secure Code Review

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Trace concrete security mechanisms

1. Establish exact review scope and base/head or inspected source identities. Read the complete relevant diff plus unchanged callers, middleware, persistence, workers, contracts, configuration and tests that determine trust. Identify principal/tenant origins, inputs, validation/canonicalization, permission checks, sensitive sinks and side effects. A dangerous API name alone is not a supported finding.
2. Trace each consequential path from attacker-controlled input to a security-sensitive operation. Inspect actual query/path/process/template/deserialization/URL handling, token/session trust, object/function permissions, logging/error disclosures, privilege-bearing configuration and resource limits. Follow alternate routes, cache hits, background work and failure/fallback behavior rather than only the intended happy path.
3. Read [secure-review-checks.md](references/secure-review-checks.md). Apply relevant DS paths: untrusted model/artifact loading, retrieval/cache tenant filters, training/evaluation provenance and LLM/tool authority boundaries. Do not require ML controls for a backend-only component or treat a model refusal as enforcement.
4. Verify whether a control actually dominates every relevant path and operates on trusted context. Check bypasses through coercion, aliases, stale caches, inconsistent normalization, alternate methods/routes and retries. Confirm version-specific framework/library behavior in official documentation when necessary; don't infer safety from a wrapper name or a proposed control.
5. Use safe bounded local tests or sanitized counterexamples where the review environment supports them. Static reasoning may substantiate a defect without a live exploit; describe preconditions and evidence limits. Scanners are supplementary and their output requires triage; do not fetch real credentials, enumerate unrelated assets or run destructive probes to strengthen a finding.
6. Report prioritized findings with precise location, source-to-sink mechanism, actor/preconditions, affected asset/rule, impact, confidence and focused correction/verification. Separate introduced regressions, relevant existing weaknesses, unresolved questions and nonblocking hardening. Avoid speculative lists, invented incidents/CVSS scores or blanket secure/insecure verdicts. If no finding is supported, state residual scope limits.

Use [secure-code-review.md](assets/secure-code-review.md). Keep review-only work read-only. If remediation is explicitly requested, implement the smallest accepted correction with negative/regression checks; don't silently rewrite business permission policy to justify the fix.

## Hand off

Use meaningful pytest checks for Python and native tools elsewhere, with synthetic identities/data, independent expected outcomes, controlled clocks/dependencies and owned-resource cleanup.

Redact secrets and sensitive records from examples/reports. Do not deploy, alter real identities/permissions, rotate live credentials, contact unrelated hosts or publish findings to others merely to apply this workflow. Review/tests-only requests do not authorize silent product remediation.

Record the result in [the record template](assets/secure-code-review.md) plus the [shared handoff fields](../_shared/RECORD.md).
