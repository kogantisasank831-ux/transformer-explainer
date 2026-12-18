---
name: ds-build-packaging
description: Produce exact, installable release artifacts, including OCI container images. Use for packaging, wheels, binaries, Dockerfiles and image hardening.
---

# Build and Packaging

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| package | Language packages, wheels, binaries, reproducible builds | [references/package.md](references/package.md) |
| container | Dockerfiles and OCI images: runtime, size, user, health | [references/container.md](references/container.md) |

## Hand off

This workflow does not itself authorize package or image publication, infrastructure apply, credential changes, protected-setting changes, deployment, production traffic, or risk acceptance.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-ci-cd-pipelines](../ds-ci-cd-pipelines/SKILL.md), [ds-software-supply-chain-security](../ds-software-supply-chain-security/SKILL.md).
