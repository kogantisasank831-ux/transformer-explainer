# Containerization record

- Component, rule IDs, owner, source/artifact identity, builder/runtime versions, and target platforms:
- Base tag/digest, final image tag/digest, command, user, ports, mounts, config/secrets, and resource contract:

| Stage / layer | Inputs and purpose | Identity / cache boundary | Runtime contents / privilege | Verification |
|---|---|---|---|---|

## Runtime behavior

Record PID 1 and signal behavior, shutdown deadline, readiness/liveness/warm-up, filesystems and writes, network/dependencies, logging, architecture/native libraries, GPU/model boundary if applicable, and prohibited-content inspection.

## Handoff

Add the shared handoff fields from `skills/_shared/RECORD.md`.
