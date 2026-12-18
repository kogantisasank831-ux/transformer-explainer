# Build and packaging record

- Component, rule IDs, owner, source revision/dirty state, candidate version and artifact type:
- Consumers, supported runtime/platform/architecture, build toolchain/config and dependency identity:

| Artifact / variant | Contents and entry points | Build command / environment | Checksum / provenance reference | Clean-install and smoke evidence |
|---|---|---|---|---|

## Reproducibility and compatibility

Record normalized inputs, generated code/assets, network use, file inclusion/exclusion, native dependencies, platform matrix, DS/model manifest if applicable, byte or functional reproducibility result, and known incompatibilities.

## Handoff

Add the shared handoff fields from `skills/_shared/RECORD.md`.
