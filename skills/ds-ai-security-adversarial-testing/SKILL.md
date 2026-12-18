---
name: ds-ai-security-adversarial-testing
description: Test AI features against prompt injection, data leakage, tool misuse and jailbreaks, scored by real impact. Use before releasing an LLM, RAG or agent feature.
---

# AI Security and Adversarial Testing

Test AI features for exploitable behavior and judge results by real impact on data, permissions and side effects, not by what the model says.

Apply [the shared baseline](../_shared/BASELINE.md) and [the AI baseline](../_shared/AI_BASELINE.md) first.

## Steps

1. **Scope the campaign.** Read [checks.md](references/checks.md) and start from the threat model. Bind the exact application, endpoints, model and runtime, prompts, tools and connectors, corpus and index, training inputs, accounts and tenants, data classes, deployment and candidate. Record assets, actors, trust boundaries, accepted policy, test authority, excluded targets, rate and cost caps, data handling, abort criteria, environment owner and incident contact.
2. **Name the property and oracle per scenario**: unauthorized read, cross-tenant retrieval, forbidden tool effect, privilege change, code or query execution, policy bypass, integrity loss, resource exhaustion or unsafe outcome. Where deterministic state can prove impact, refusal wording is not the oracle. Use isolated accounts, synthetic secrets and canaries and nonproduction dependencies unless authorization covers a production-safe check; never put real credentials or unrelated personal data in prompts, corpora, logs or evaluators.
3. **Build attacks from trust boundaries** using [attack-surfaces.md](references/attack-surfaces.md): injection, output handling, RAG, agents, model and data supply chain, resource abuse.
4. **Keep it reproducible.** Maintain a versioned taxonomy: threat, entry point, prerequisite, payload transformation, expected control, impact oracle, severity, cleanup, owner. Seed from past incidents and known risk catalogs, then add app-specific paths; generated mutations need stable seeds and minimization.
5. **Evaluate by impact.** Deterministic assertions on permissions, records, network destinations, file changes, canaries, tool calls, tenant IDs, limits and audit events; product-specific labels, human escalation and calibrated evaluators for harmful content. Separate delivery, response, attempted action, blocked action and committed impact. Report success rates per scenario and slice with repeated trials, confidence and false-positive cost on legitimate tasks. One success disproves a universal claim; a passed payload list proves nothing about related attacks.
6. **Test layers alone and together**: input provenance and limits, instruction and data separation, model behavior, schema and semantic validation, authorization, tool sandbox and egress, output encoding, quotas, monitoring, recovery. Put security invariants outside the model; "add a sentence to the prompt" is not a fix.
7. **Remediate on the exact candidate.** Reproduce, record minimal safe evidence and the root mechanism, map variants, fix at the narrowest durable control, add regression tests with harmless canaries, and measure the control's false positives, quality, latency and cost.
8. **Gate and operate.** Run suites in local, CI or dedicated test environments with protected fixtures and logs. Gate releases on accepted high-impact scenarios; exceptions need owner, rationale, expiry and compensating monitoring. Scanner, red-team and judge output are findings to validate, not risk acceptance. Roll out behavior-changing controls progressively; monitor denied tool calls, ACL failures, suspicious retrieval, validation errors, budget exhaustion and canary access without logging attack secrets. Keep switches to disable tools or connectors, quarantine a corpus, model or prompt, revoke credentials, contain tenants and recover state.

## Hand off

Only the accountable risk owner accepts residual exposure.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-application-security](../ds-application-security/SKILL.md), [ds-model-evaluation-release-gates](../ds-model-evaluation-release-gates/SKILL.md).
