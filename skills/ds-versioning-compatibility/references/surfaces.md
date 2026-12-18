# Per-surface versioning rules

Read in step 4 of SKILL.md for the surfaces in scope.

- **Packages:** apply the accepted policy to the declared public API. Under SemVer, incompatible change → major, compatible feature → minor, compatible fix → patch; pre-releases promise no stability. Follow the ecosystem's own specification where it differs.
- **HTTP and RPC:** one authoritative version location and negotiation rule (not path, header and media type at once); additive-field behavior, required vs optional, defaults, error contracts, pagination, idempotency, client tolerance. Never reuse a version ID for changed semantics.
- **Events, files, stored data:** schema identity, producer and consumer compatibility, unknown fields, defaults, enum evolution, keys and partitions, ordering, replay, retention. Expand then contract, and measure consumer adoption before removal. A DB migration version is not the app release version.
- **Config, saved state, checkpoints:** parser version, defaults, validation, unknown and deprecated fields, upgrade and downgrade path, whether older binaries can read newer state. Reject incompatible input instead of coercing it.
- **DS and ML:** version the compatible set (dataset snapshot, feature definitions, label schema, weights, tokenizer, preprocessing, prompt, guardrails, thresholds, corpus and index, runtime, precision, output schema) and bind evaluation evidence to the whole set; a model version alone says nothing about training-serving or retrieval compatibility.
