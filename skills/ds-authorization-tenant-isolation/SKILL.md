---
name: ds-authorization-tenant-isolation
description: Design, inspect or implement scoped authorization and tenant isolation for backend and data science systems. Use for object/function permissions, policy matrices, query/cache/retrieval scoping, workers and model/tool side effects. Bind authority to verified identity, deny unspecified access and verify cross-tenant/privilege negatives at actual boundaries. Preserve accepted policy and distinguish local tests from real storage/enforcement evidence. Do not treat authentication, unguessable IDs or prompt instructions as authorization.
---

# Authorization and Tenant Isolation

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Map policy to every consequential path

1. Establish trusted principal/tenant origins, roles/attributes/relationships, resources, actions and accepted permission rules. Create a small decision matrix including missing/unknown identity, ownership, tenant and privilege changes. Keep unresolved sharing/admin/break-glass policy explicit; don't invent a global-admin bypass or infer permission from existing permissive code.
2. Enforce decisions at trusted server/service/data boundaries, not only the UI/client or model prompt. Validate object/action/tenant scope before returning private content or executing effects. Treat request body/query/header IDs and model/tool arguments as untrusted selectors; bind authority from verified context and check their consistency. Deny unspecified access and fail closed on relevant policy/check failure.
3. Read [authorization-checks.md](references/authorization-checks.md). Trace all read/write/list/bulk/export/file/cache/retrieval/job paths and their error behavior. Scope queries and updates as appropriate, avoiding check-then-use gaps; verify the same authorized object/version is acted upon. Unguessable IDs, authenticated users and database row existence are not permission proofs.
4. Keep cache/retrieval keys and permission revalidation aligned with accepted revocation/freshness rules. A prior authorized cache fill must not bypass a later caller's access check. For async work propagate trustworthy actor/tenant/job context and establish authority at the accepted execution/effect boundary; broad service credentials do not grant the initiating user universal access.
5. For RAG/agents, apply resource-level filters/permission checks and trusted tool gateways regardless of generated instructions, claimed tenant or document content. Keep outputs, metadata/counts and error disclosure scoped. Define defense in depth through real storage/index policies where appropriate, but don't claim RLS or vector filtering is implemented from an application unit test.
6. For an authorized change, implement the smallest correct policy path and meaningful negative/regression cases: same IDs across tenants, allowed same-tenant access, foreign object/action, request-context tampering, cache hit/miss, worker/tool arguments and applicable stale permission. Assert denial before data disclosure/effects and retain allowed behavior. Test real query/store enforcement separately when required; record mock boundaries honestly.

Use [authorization-record.md](assets/authorization-record.md). Update accepted policy and code/test links together without treating an agent's proposed matrix as business approval. Review-only scope remains read-only; no real tenant/role migration or access grant is implicit.

## Hand off

Use meaningful pytest checks for Python and native tools elsewhere, with synthetic identities/data, independent expected outcomes, controlled clocks/dependencies and owned-resource cleanup.

Redact secrets and sensitive records from examples/reports. Do not deploy, alter real identities/permissions, rotate live credentials, contact unrelated hosts or publish findings to others merely to apply this workflow. Review/tests-only requests do not authorize silent product remediation.

Record the result in [the record template](assets/authorization-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
