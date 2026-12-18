---
name: ds-rag-engineering-evaluation
description: "Build and evaluate retrieval-augmented generation: ingestion, chunking, retrieval, grounding and citations. Use for RAG features."
---

# RAG Engineering and Evaluation

Build retrieval-augmented generation whose answers are grounded in authorized, current sources, and evaluate retrieval and answers separately.

Apply [the shared baseline](../_shared/BASELINE.md) and [the AI baseline](../_shared/AI_BASELINE.md) first. Documents, metadata, links and retrieved passages are untrusted; authority, access and freshness come from trusted metadata and policy.

## Steps

1. **Define the grounding contract.** Read [checks.md](references/checks.md). Record user decision, query and answer populations, source authorities and precedence, freshness and effective-time rules, languages and modalities, confidentiality and tenant boundaries, citation behavior, abstention and fallback, latency and cost, quality measures, whether model knowledge beyond the evidence is allowed and how conflicts are shown.
2. **Bind identities**: corpus snapshot and manifest, document and ACL versions, parser and OCR, normalization and dedup, chunker and parameters, metadata schema, embedding model, index config, query, retrieval and reranker versions, prompt, model and schema, environment. Keep source → parsed doc → chunk → embedding → index → served snapshot traceable.
3. **Build the corpus with its lifecycle.** Inventory owners, purpose, license and privacy limits, retention, update and deletion paths, legal holds, canonical IDs, revision and effective times, access policy. Quarantine corrupt, unowned or ineligible content and keep parser errors visible (missing pages mean an incomplete corpus). Parse structure for the modality (headings, tables, code, pages, captions, relations); tune chunk size, overlap and parent-child context on real questions; keep offsets and stable citations; deduplicate without erasing conflicting versions; manifest any nondeterministic step.
4. **Enforce access in retrieval.** Propagate authorization metadata to every derived object, filter before content crosses the user or tenant boundary, and recheck at assembly; never retrieve broadly and ask the model to hide passages. Test update, revocation, tombstones and deletion through chunks, embeddings, replicas, caches and backups. Publish immutable index versions or transactionally, after checking counts, hashes, embedding dimensions, metadata completeness and sample round trips; never expose a partial mixed version, and keep a rollback target.
5. **Engineer retrieval and answers.** Start from a measured baseline; compare lexical, dense and hybrid retrieval on real query classes; set filters, top-k, score fusion and reranking from evidence. Treat rewriting, expansion, decomposition and hypothetical documents as fallible: keep the original query, cap fan-out, record which subquery found each passage, and take tenant and permission filters from application state, never from generated text. Assemble context inside a token budget, deduplicated, with provenance, conflicts and effective dates. Abstain, clarify or fall back when evidence is empty, stale, conflicting or below threshold. Citations point to a stable source, revision and passage, support each material claim and are accessible to the user; a citation's presence is not its correctness.
6. **Evaluate components, system and operations** with [evaluation.md](references/evaluation.md): dataset design, retrieval metrics, answer quality, ablations and production signals.

## Hand off

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-model-evaluation-release-gates](../ds-model-evaluation-release-gates/SKILL.md), [ds-ai-security-adversarial-testing](../ds-ai-security-adversarial-testing/SKILL.md).
