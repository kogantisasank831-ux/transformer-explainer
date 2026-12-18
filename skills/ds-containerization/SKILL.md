---
name: ds-containerization
description: Design, implement, or review OCI-compatible container images for backend and data science workloads. Use for build contexts, multi-stage builds, base-image identity, dependency layers, non-root execution, filesystem and secret boundaries, signals and shutdown, health probes, multi-architecture images, accelerator compatibility, model assets, image testing, and digest-based handoff. Keep image build, registry publication, and deployment distinct.
---

# Containerization

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Define the runtime image contract

1. Identify the process or processes, listening interfaces, ports and protocols, startup command, runtime user, writable paths, configuration and secret sources, persistent data, outbound dependencies, health semantics, shutdown deadline, resource profile, supported architectures, and orchestrator or runtime expectations. Prefer one primary service responsibility per image while allowing deliberate helper processes with explicit supervision.
2. Read [the container checks](references/checks.md). Choose a trusted, maintained base compatible with required libc, CA certificates, time zones, native libraries, accelerators, and security policy. Record its tag and immutable digest. A small image that lacks required runtime behavior is not an improvement.
3. Minimize and explicitly control the build context with ignore rules. Keep credentials, `.git`, local environments, data, caches, test outputs, and unrelated models outside the context. Never place secrets in Dockerfile or Containerfile instructions, build arguments, image layers, history, labels, or committed files. Use the builder's secret mechanism only when an authorized build truly needs one.

## Separate construction and runtime stages

Use multi-stage builds or the native equivalent so compilers, package managers, headers, test tools, and source are absent from the runtime stage unless required. Pin base-image digests and dependency resolution while retaining a reviewed update process. Order stable dependency layers before frequently changed application content, and use cache mounts without making caches unverified release inputs.

Copy the exact built application artifact and required runtime files into the final stage. Set explicit working directory, user and group, ownership, entry point, and arguments. Use exec-form invocation or an entrypoint that forwards signals and exit codes. Ensure PID 1 behavior, graceful termination, child reaping where relevant, and non-zero failure propagation are correct.

Run as a numeric non-root identity when the application permits it. Drop unneeded capabilities, avoid privilege escalation, define read-only root filesystem compatibility, and use declared temporary or persistent mounts for writes. Listen on intended interfaces, log to standard streams, keep configuration outside the image, and mount secrets at runtime with narrow access. Do not bake environment-specific endpoints or credentials into one promoted image.

## Handle platform and data-science needs

Build only required architecture variants and verify native dependencies. For GPU or accelerator workloads, document host-driver versus image-runtime responsibility, CUDA/ROCm/framework compatibility, device access, shared memory, model size, compilation cache, and health behavior. Bind model, tokenizer, or index artifacts by digest or include them deliberately; avoid mutable downloads during startup unless accepted and observable.

Define startup, readiness, and liveness checks from real semantics. Readiness should fail until the service can accept its supported workload. Liveness should detect unrecoverable process failure without causing restart loops during normal warm-up. Keep deep dependency diagnostics out of high-frequency probes when they can amplify outages.

## Test the image as shipped

Build from the exact source candidate and inspect history, layers, manifest, architecture, user, permissions, exposed metadata, and prohibited content. Run the image with its final command, non-root user, expected mounts, read-only filesystem where required, constrained resources, and production-like configuration. Verify startup, supported endpoint or job smoke, health transitions, signal handling, graceful shutdown, exit codes, logs, temporary-file behavior, and absence of source-tree dependencies.

Record the content digest; tags remain mutable references. Coordinate vulnerability, SBOM, and signature evidence with supply-chain controls. Registry push, retagging, signing-key use, and deployment are separate authorized actions. A locally running container does not establish registry or cluster behavior.

## Hand off

This workflow does not itself authorize package or image publication, infrastructure apply, credential changes, protected-setting changes, deployment, production traffic, or risk acceptance.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
