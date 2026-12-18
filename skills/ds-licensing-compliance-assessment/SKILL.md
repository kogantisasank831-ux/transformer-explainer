---
name: ds-licensing-compliance-assessment
description: Check software, data and model licenses and compliance obligations from actual evidence. Use before shipping third-party code, data or models.
---

# Licensing and Compliance Assessment

Establish from evidence whether the exact release candidate may use and ship its code, data, models and assets, and what obligations it must meet. This supplies evidence and open questions, not legal advice or certification.

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal and confidential data.

## Steps

1. **Set the decision boundary.** Read [checks.md](references/checks.md). Name product, candidate, delivery model (internal, distributed, SaaS, embedded), repositories and branches, build, container, package and deploy artifacts, jurisdictions and customers, owner, the decision requested, the accepted organizational policy and the legal escalation path.
2. **Inventory everything delivered**, with exact version, digest or commit and source: direct and transitive deps, build tools that end up in deliverables, base images and OS packages, vendored or copied code and snippets, generated code, frontend bundles, fonts, icons and media, docs, datasets and labels, schemas, models, checkpoints and tokenizers, prompts, embeddings and corpora, APIs and services. Inspect the final artifact, not just manifests. Keep unknown and unlicensed items visible; being downloadable is not permission.
3. **Collect license and provenance evidence**: license text, copyright and notice files, headers, package metadata, upstream release, purchase or contributor terms, data and model cards, provider terms, preferring exact-release evidence. Scanner output and metadata are leads. Normalize to current SPDX identifiers and expressions, keeping dual licenses, exceptions, file-level differences and `LicenseRef` items. Keep the project's outbound license apart from component licenses. For data and ML trace source, owner, license or contract, permitted purpose, redistribution, derivative-output terms, attribution, geography, retention and use restrictions; privacy, security, export control and IP questions go to their own owners.
4. **Map obligations** per component and use: license text and notices, attribution format, modification marking, source or corresponding-source availability and offer period, relinking information, patent terms, trademark limits, redistribution and network-use clauses. Do not infer legal effect from labels like "permissive" or "copyleft". Combinations (copying, static or dynamic linking, plugins, containers, client delivery, model adaptation, dataset merging, hosted access) follow the accepted legal interpretation; record facts and questions for counsel instead of coding conclusions into a scanner.
5. **Build a compliance matrix**: requirement, why it applies, artifact or component, control, evidence, status (compliant, gap, not applicable, unknown, accepted exception), owner, review date; law and contract kept apart from policy and optional standards. No finding is not compliance.
6. **Remediate**: remove or replace incompatible or unverifiable components, obtain permission, change the architecture, or fulfil obligations with notices, attribution, source bundles and documented modifications; check replacements keep functional, security, performance and quality requirements. Automate inventory, SBOM, SPDX, allow/deny/review policy, missing-notice and artifact-content checks where reliable. An override needs a legal or policy owner, rationale, affected versions, expiry and compensating action.
7. **Gate the exact candidate.** Rebuild or inspect it and verify component inventory, license and notice bundle, attribution UI or docs, source and offer materials, model and data terms, and customer deliverables, with publication locations available for the required period; bind approval to the artifact digest and delivery model. Reassess when any dependency, image, asset, dataset, provider term or delivery model changes.

## Hand off

A clean scan, a generated SBOM, a top-level LICENSE file or a past approval does not prove this candidate is compliant. Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-software-supply-chain-security](../ds-software-supply-chain-security/SKILL.md), [ds-privacy-data-protection](../ds-privacy-data-protection/SKILL.md).
