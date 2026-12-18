# RAG evaluation detail

Read in step 6 of SKILL.md.

- **Dataset:** versioned queries with relevance judgments, expected answers or key claims, answerability, source, time and tenant context, important slices. No corpus, query or answer leakage between development and locked release sets. Include no-answer, ambiguous, temporal, conflicting-source, multilingual, long-tail, ACL-negative, poisoned-document and indirect-injection cases.
- **Retrieval alone:** coverage plus recall@k, precision@k, MRR or nDCG where their judgment assumptions fit. Diagnose misses by stage: ingestion, parsing, chunking, metadata, query transformation, embedding, filtering, fusion, reranking. A fluent generator must not hide a retrieval miss.
- **Answers:** task correctness, claim-level support, completeness, relevance, abstention, citation entailment and accessibility, safety, privacy, structured contract, latency, cost. Human or deterministic checks for consequential claims. Model judges: calibrate on labeled examples, record prompts, models and disagreement; judge confidence is not ground truth.
- **Ablations and counterfactuals:** no retrieval, irrelevant context, supporting passage removed, conflicting passage, swapped version. Check the answer actually follows the evidence. Compare exact components and snapshot, with repeated runs where needed.
- **Operations:** ingestion lag, index health, zero and low-result rates, ACL-filter outcomes, stale citations, abstention, sampled quality, latency, tokens, cost. Trace query transformations, document IDs and scores, prompt and model versions with content redacted. Define behavior when source, embedder, index, reranker or model fails. Roll out corpus and pipeline changes separately so regressions can be localized and rolled back.
