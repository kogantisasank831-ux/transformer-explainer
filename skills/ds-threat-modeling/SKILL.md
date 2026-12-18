---
name: ds-threat-modeling
description: Create or revise a scoped threat model for backend and data science products from architecture, accepted logic and current evidence. Use before risky design/change to map assets, actors, data flows, trust boundaries and prioritized abuse cases with controls and verification tasks. Cover ordinary backend authorization/data flows and applicable ML/RAG/agent threats without inventing exploitation or compliance claims. Do not run penetration tests, change security policy, remediate code or deploy from a modeling-only request.
---

# Threat Modeling

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep accepted intent, observations, hypotheses, proposed controls and unknowns distinct.

## Model the concrete system and adversaries

1. Define component/change scope, architecture/logic revisions, critical business operations and assets: tenant/customer data, identities/secrets, money or consequential side effects, availability, model/data integrity and audit evidence as applicable. Identify actors, privilege levels and attacker capabilities from evidence; mark missing deployment/security assumptions.
2. Map entry points, processes/stores, identities/permissions and data/control flows, including async workers, caches, logs, admin/CI paths and external providers. Mark trust boundaries where origin, tenant, authority, execution environment or data sensitivity changes. Use a compact diagram or table grounded in actual evidence; don't invent infrastructure to fill blanks.
3. Read [threat-model-checks.md](references/threat-model-checks.md). Derive concrete abuse paths using a framework such as STRIDE where useful: actor/preconditions, entry/flow, trust boundary crossed, failed invariant, affected asset and consequence. Trace each threat to the actual design/rule. Separate observed weaknesses, plausible hypotheses and demonstrated exploitation; do not report hypothetical incidents as fact.
4. Prioritize by consequence, exposure/preconditions and existing evidence using the project's method or an explicit qualitative scale. Keep severity, likelihood, confidence and acceptance distinct; don't fabricate numeric risk/CVSS scores or treat a checklist total as security assurance. Include ordinary auth/tenant/effect paths before applicable AI-specific concerns.
5. Inventory controls as observed implemented, reported unverified, proposed or absent/unknown. Evaluate prevention, containment, detection and recovery together. Define a proportionate remedy, verification/negative case, proposed owner and unresolved decision for consequential threats. Authentication, a model refusal or an audit log alone does not establish object authorization or prevention of side effects.
6. Produce a scoped threat register, residual risks and prioritized design/test tasks. Link accepted changes and decisions back to project logic/security requirements; risk acceptance requires the actual authorized owner/evidence, not an agent's recommendation. Keep modeling-only work read-only and do not run probes/exploits, rotate secrets or implement controls unless separately requested.

Use [threat-model.md](assets/threat-model.md). State review triggers such as new trust boundaries, data/model/tool sources or privilege changes. A documented model is not a penetration-test result, certification, legal compliance verdict or proof of vulnerability absence.

## Hand off

Execute only checks within the requested scope and an appropriate authorized environment. Preserve normal runner failures, including collection/no-tests errors and missing or skipped required cases. Do not weaken assertions, baselines or targets to obtain green results. Assessment/modeling-only requests produce evidence and remedies rather than silently modifying code or running attacks.

Retain the release policy when evaluating or preparing a candidate: thorough relevant local checks, mandatory candidate-matched pytest unit and applicable integration/contract/regression CI gates for Python (native equivalents elsewhere), safe candidate/server smoke before promotion and basic post-deployment verification.

Report concrete outcomes, residual risk and scoped next work. Do not deploy, provision infrastructure, rotate real secrets, publish shared test/broker results or train/download models merely to apply this skill.

Record the result in [the record template](assets/threat-model.md) plus the [shared handoff fields](../_shared/RECORD.md).
