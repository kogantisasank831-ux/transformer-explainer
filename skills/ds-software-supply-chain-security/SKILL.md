---
name: ds-software-supply-chain-security
description: Assess or implement scoped software supply chain controls for backend and data science products. Use for dependency origin, build isolation, CI trust, artifact integrity, SBOMs, provenance verification, and model/package acquisition. Separate compatibility from trust and bind evidence to the exact artifact.
---

# Software Supply Chain Security

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Trace the delivery chain

1. Map source revision, registries, direct/transitive/build dependencies, build scripts/plugins, CI runners, caches, base images, artifact stores, and consumers. Inspect lockfiles and actual resolution evidence; a manifest alone is not the shipped inventory. Include downloaded models, tokenizers, custom loader code, datasets, and notebook bootstraps when applicable.
2. Read [the supply-chain checks](references/checks.md). Identify where untrusted input can execute, alter artifacts, access credentials, or cross from pull-request checks into trusted release jobs. Inspect triggers, checkout refs, token permissions, reusable actions, publish identities, and cache keys. Do not give privileged credentials or release authority to untrusted builds.
3. Define artifact acceptance from independently trusted policy: exact digest, canonical source/revision, allowed builder and signing identity/issuer, build type/workflow, and relevant inputs. Use established ecosystem verification tools. Verify signature, subject-to-digest binding, and provenance expectations. A signature, mutable tag, checksum from the same channel, self-asserted builder name, or SBOM alone does not prove trusted origin.
4. Generate or inspect an SBOM for the actual candidate. Record format, tool/version, artifact digest, generation scope, exclusions, and scanner intelligence age. Reconcile installed/shipped content with inventory. Keep component inventory, vulnerability intelligence, provenance, and licensing as distinct claims.
5. Implement only authorized controls through existing build conventions: lock/hash enforcement where supported, scoped registries, isolated trusted release paths, least-privilege short-lived identities, immutable promotion, and required verification failures that stop release. A pinned version can still be malicious; updating a version does not recover a compromised publisher or runner.

## Exercise rejection behavior

In an isolated boundary, test valid artifacts and altered bytes, wrong signer/issuer, unexpected source/ref/builder, missing or malformed provenance, unexpected inputs, and mismatched SBOMs. Confirm failure reaches the release gate instead of being ignored. Distinguish local policy-unit checks from real cryptographic, registry, admission, and CI enforcement. Preserve the exact digest and a previously verified recovery candidate.

## Hand off

This workflow does not itself authorize deployment, migration, live probing, risk acceptance, or certification.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
