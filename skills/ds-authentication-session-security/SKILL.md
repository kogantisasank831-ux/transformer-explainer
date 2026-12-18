---
name: ds-authentication-session-security
description: Design, inspect or implement scoped authentication and session controls for backend and data science products using established identity/framework libraries. Use for token verification, login/logout, cookie/session lifecycle, federation, reset/recovery, service identity and reauthentication boundaries. Separate authentication from object/tenant authorization, preserve accepted policy and verify failure paths. Do not roll custom identity/crypto protocols, treat decoded claims as verified, modify real accounts or deploy from a design/review request.
---

# Authentication and Session Security

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Establish identity and lifecycle contracts

1. Map humans/services/workers, identity provider, trust boundary, token/cookie transport, relying parties and session store. Read the supported framework/provider configuration and accepted issuer/audience, credential/recovery, lifetime, logout/revocation and reauthentication policies. Mark consequential missing decisions rather than inventing universal durations or lockout thresholds.
2. Keep credential/token parsing separate from verification and authorization. Use established supported libraries/provider integration. For bearer/federated tokens verify the required cryptographic/protocol checks and accepted claims/context for that token type; unverified decoded payloads, request headers or model-supplied identity never establish a principal. Bind trusted principal/tenant context for downstream permission checks.
3. Read [identity-session-checks.md](references/identity-session-checks.md). Implement only the requested boundary: validation, safe principal construction, lifecycle/state transition or framework wiring. Preserve fail-closed handling for missing, malformed, expired, revoked or invalid authority, and ensure rejection precedes protected effects. Don't design a custom JWT verifier, password cipher or identity protocol.
4. Define session ownership and transitions: creation, privilege/login renewal, refresh, idle/absolute expiry, logout, compromise/recovery and concurrent/replayed refresh where relevant. Server invalidation and client cookie deletion are distinct. Use trusted time and supported secure randomness; distributed revocation requires real shared-state/provider semantics rather than a process-local assertion.
5. Protect the actual transport and browser context: appropriate cookie/TLS attributes, CSRF defense for ambient credentials, federation redirect/state/nonce/PKCE checks where applicable, and no credentials in URLs/logs or unsafe browser storage by default. CORS and SameSite alone do not establish every permission/CSRF guarantee. Treat password recovery, enrollment and account linking as identity-sensitive paths.
6. For authorized implementation, use controlled clocks, fake verified-provider responses and isolated sessions to exercise accepted positive/negative/lifecycle cases, then identify real provider/crypto/browser/store integration evidence still needed. Verify no unauthorized effects, generic safe errors and redaction. Keep provider mocks labeled: passing claim-validation units does not prove signature verification, TLS, MFA or real federation interoperability.

Use [identity-session-record.md](assets/identity-session-record.md). Keep object/action/tenant authorization separate and apply that workflow where needed. Do not change real users, MFA, provider configuration or live session populations as an incidental local coding step.

## Hand off

Use meaningful pytest checks for Python and native tools elsewhere, with synthetic identities/data, independent expected outcomes, controlled clocks/dependencies and owned-resource cleanup.

Redact secrets and sensitive records from examples/reports. Do not deploy, alter real identities/permissions, rotate live credentials, contact unrelated hosts or publish findings to others merely to apply this workflow. Review/tests-only requests do not authorize silent product remediation.

Record the result in [the record template](assets/identity-session-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
