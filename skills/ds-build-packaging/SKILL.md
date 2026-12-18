---
name: ds-build-packaging
description: Design, implement, or review deterministic build and packaging workflows for backend and data science products. Use for native build tools, version and metadata rules, dependency and file inclusion, Python wheels and source distributions, JavaScript bundles, JVM archives, native binaries, model bundles, clean-environment installation, checksums, and exact-candidate artifacts. Keep building, publishing, and deployment as separate evidence states.
---

# Build and Packaging

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the artifact contract

1. Identify each consumer, supported runtime, operating system, architecture or accelerator, install or launch method, public entry points, package name and namespace, version source, compatibility promise, license/notice needs, and required runtime files. Define whether the output is a library, service bundle, executable, frontend asset, plugin, schema/client package, model bundle, or another deployable artifact.
2. Read [the build checks](references/checks.md). Use the repository's native build system and one authoritative metadata source. Map source revision and dirty-tree state to artifact version, filename, embedded metadata, checksums, and release channel. Avoid ambiguous `latest`, duplicated version constants, and rebuilding a supposedly identical candidate from another commit.
3. Define build, development, test, optional, platform-specific, and runtime dependencies. Pin or lock application and toolchain inputs according to accepted policy; declare supported ranges for reusable libraries where appropriate. Do not copy credentials, local paths, caches, notebook outputs, test secrets, or unrelated repository files into the artifact.

## Make the build controlled

Build from a clean source snapshot with a recorded toolchain, dependency resolution, platform, configuration, locale/timezone, generated-code inputs, and network policy. Isolate build dependencies from runtime contents. Normalize timestamps, ordering, paths, ownership, and generated metadata when byte reproducibility is required. Otherwise define functional reproducibility and compare manifests plus normalized content.

For Python, prefer standards-based `pyproject.toml` metadata and the selected build backend; build and inspect source distributions and wheels rather than invoking legacy `setup.py` commands directly. For JavaScript/TypeScript, JVM, .NET, Go, Rust, C/C++, native applications, and frontend bundles, follow the existing package manager or compiler and preserve lockfile/module evidence. Do not introduce a second build system without a concrete need.

For DS/ML artifacts, bind model weights, tokenizer, preprocessing or feature schema, label map, inference signature, framework/runtime, precision or quantization, evaluation reference, license, and checksums. Store large data or models in an accepted artifact store when required and package immutable locators or manifests. Do not silently download mutable artifacts at runtime.

## Verify the built artifact

Inspect the archive or binary manifest for required and forbidden files, metadata, permissions, entry points, dynamic/native libraries, licenses, source maps, and debug symbols according to policy. Generate checksums and preserve the source revision, build command, toolchain, dependency lock, and artifact identity. Coordinate SBOM, signing, attestations, and registry trust with the supply-chain workflow rather than claiming them from a successful compile.

Install or unpack the artifact in a clean supported environment without the source tree on the import or execution path. Exercise imports, CLI or service startup, resource lookup, configuration loading, serialization/API compatibility, and a small functional smoke. Test supported platform/runtime variants and installation from the actual wheel, archive, package, or executable. A source-tree test does not prove the package is complete.

Build the exact candidate once for promotion. CI should publish immutable build outputs to an authorized staging registry or artifact store only after required gates; CD should promote by digest or checksum rather than rebuild. Actual upload, public release, registry mutation, signing-key use, and deployment remain separate authorized actions.

## Hand off

This workflow does not itself authorize package or image publication, infrastructure apply, credential changes, protected-setting changes, deployment, production traffic, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
