# Configuration reference

This is the reference for `rag.yaml`. Most projects need only a `.env` file: see [ENV.md](ENV.md).

The executable schema is `config.schema.json`; generate it with `rag schema`.
Earlier chat YAML was illustrative. Use the examples shipped with this implementation.
All unknown settings are errors, including inside disabled sections. All optional sections default to `enabled: false`.
No operation enables a missing dependency automatically. Core limits, type validation and configured access policies always apply.

See [FEATURES.md](FEATURES.md) for deployment pools, scoring methods, PDF page routing, semantic guards, parent expansion,
bulk/database ingestion, structured output and offline evaluation.

## Sections

| Section | Purpose / dependency |
|---|---|
| `tracking` | Always on: PostgreSQL address variable, table prefix, retention, text storage, resuming; see [TRACKING.md](TRACKING.md) and [WORKFLOW.md](WORKFLOW.md) |
| `planning` | Optional question decomposition and approved evidence collection; requires generation; replaces auto_route |
| `evidence_check` | Optional pre-answer requirement coverage/conflict checking |
| `followup_retrieval` | Optional bounded document searches for evidence gaps; requires evidence_check and retrieval |
| `storage` | `backend`, connection environment variable, namespace; required for ingestion/retrieval |
| `embeddings` | `litellm` alias or local `sentence_transformers` model, dimensions, batch size, revision |
| `ingestion` | File allowlist, extractor, PDF mode/fallback, size/page limits, chunk strategy |
| `retrieval` | Keyword/vector/hybrid, candidate count, top_k, optional raw-score filters and query recovery |
| `reranking` | Local CrossEncoder model; requires retrieval and local-models extra |
| `generation` | Model alias, citations, prompt file, context character budget; requires an evidence source |
| `confidence` | Evaluator alias, support/completeness thresholds; requires generation |
| `escalation` | Model alias and attempt limit; requires confidence |
| `fallback` | One-level alias-to-backup lists for availability failures; lists are not recursively expanded |
| `retry` | Additional attempts per alias and bounded exponential backoff |
| `guardrails` | Local rules or LiteLLM Proxy forwarding |
| `live_data` | Source connections, trusted query templates, typed parameters, optional automatic routing |
| `api` | API-key environment reference, host/port, trusted static scope |
| `limits` | Overall model-call budget, model timeout, cooperative request deadline, question character limit |
| `metadata` | Typed fields and permitted filter operators; mandatory filter and trusted scope fields |
| `routing` | LiteLLM deployment selection, cooldowns, optional Redis counters |
| `retrieval_scoring` | Raw/linear/sigmoid/LLM/custom relevance, threshold before query recovery |
| `parent_expansion` | Fetch same-version parent sections/documents under the same filters |
| `bulk_ingestion` | JSONL manifests with metadata and stable document IDs |
| `db_ingestion` | Snapshot/incremental indexing from approved live SQL tools |
| `structured_output` | JSON Schema validation and optional provider enforcement |
| `evaluation` | Built-in or Ragas dataset evaluation |
| `models` | Alias definitions containing a literal model or model environment reference, endpoint/key references |

CLI commands are available as an interface; each underlying operation checks its feature gate.
Configuration validation makes no database connections and no model calls. Optional modules/environment values
are checked when an enabled operation first needs them; a missing extra produces an explicit install instruction.

## Separate files

`models_file` replaces inline `models`. `metadata_file` replaces inline `metadata`.
`tools_file` loads a live-data mapping and combines it with `live_data: {enabled: true}`.
It is not read when live data is disabled. These file contents are mappings, not wrapped in another top-level section.
All referenced files and the SQLite storage path are relative to the main YAML's directory. CLI input paths are relative
to the shell's working directory. Model secrets are never placed in YAML; `.env` loading is not automatic.

For PDF/image OCR install `[ocr]`; for local VLM conversion install `[vision]`.
Image files require explicit `pdf_mode: ocr` or `vlm`; native mode does not silently enable OCR.
Docling 2.130.0 is pinned and its adapter API was inspected; model conversion was not run in this environment.

## Chunking

- `recursive`: paragraph/sentence/word-aware windows; `size` and `overlap` are **characters**.
- `structure`: preserve Markdown heading boundaries and PDF page provenance, then character windows.
- `token`: actual configured Hugging Face tokenizer; `size` and `overlap` are tokens. Requires `tokenizer` and tokenizers extra.
- `semantic`: embed paragraphs, split when adjacent cosine similarity is below `semantic_threshold` or the character size
  limit is reached. Requires embeddings and `overlap: 0`. The semantic threshold is not an answer-confidence score.

```yaml
ingestion:
  enabled: true
  chunking:
    strategy: token
    tokenizer: your-approved-tokenizer-repository
    size: 512
    overlap: 64
```

Changing chunking settings and re-ingesting replaces the old document chunks. Semantic chunking and embedding share the
model-call budget; raise it explicitly for a large ingestion batch. Plain text extraction requires UTF-8 and fails on invalid bytes.

## Retrieval confidence and recovery

`retrieval.min_score` optionally filters raw backend scores. `min_rerank_score` applies after a configured reranker.
Thresholds must be calibrated per backend/model; RRF values are especially small and are not percentages.
Without a threshold, nonempty retrieval is only candidate availability, not proof of relevance.
Recovery triggers when fewer than `recovery.min_hits` survive; it rewrites the query and searches again with identical
mandatory/user filters. Recovery is off unless explicitly enabled. No stronger model can replace missing evidence.

## Quality and escalation

With the default `method: claim_support`, the evaluator returns checked claims, supporting source IDs, question requirements and reasons.
The package calculates:

- support = supported checked claims / total checked claims;
- completeness = addressed checked requirements / total checked requirements.

Claim text must be an exact substring of the answer; its supporting IDs must exist in supplied evidence. The model decides
whether the evidence supports the claim. This method does not use the model's self-reported numeric confidence; the opt-in `llm_rubric` method does use numeric judge scores.
With default `aggregation: all`, both configured thresholds must pass. Other methods and weighted aggregation are described in FEATURES.md. Missing/invalid evaluator JSON, empty claim lists or exhausted check budgets withhold
an unchecked answer (`not_assessed`). Invalid/missing required citation IDs also reject an answer.
A low checked score can trigger the escalation model once (or the configured maximum), then the answer is checked again.
Still below thresholds: abstain. Evaluation omissions/errors remain possible; use labelled questions to tune thresholds.

## Reliability and budgets

The package uses LiteLLM Router for each dispatch. Router/provider implicit retries and fallbacks are disabled, while
our explicit loop uses the YAML retry and fallback configuration. This makes all actual client dispatches—including
judge/rewrite calls, retries and fallback attempts—share one budget. Tests verify this against a local HTTP endpoint.
Local embedding batches and reranking are also counted as model operations. Docling's internal extraction model work is
not included in this count and is instead controlled by file/page limits; ingestion has a cooperative deadline.

Only timeout, connection, rate-limit and server-availability errors retry/fallback. Authentication, invalid configuration,
and content-policy rejection do not. Each fallback model undergoes the same output checks. Guardrail rejection never
causes fallback. Model aliases must be explicitly configured with endpoints approved for the data they will receive.

## Guardrails

The choices, prompts and `.env` settings are in [GUARDRAILS.md](GUARDRAILS.md).

```yaml
guardrails:
  enabled: true
  mode: local_rules
  blocked_patterns: ['(?i)example-forbidden-pattern']
  redact_patterns: ['\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b']
```

Patterns are trusted administrator configuration; avoid pathological regular expressions.
Local rules apply to questions, extracted/retrieved text, live evidence sent to the model and generated answers.
They do not automatically anonymize metadata/source filenames; define those fields appropriately.

For `litellm_proxy`, point each active model alias at your deployed LiteLLM Gateway and configure its `guardrails` list.
The package forwards that list in the request. Configure mandatory gateway policies with `default_on: true` on the gateway;
this package does not install or verify external guardrail providers. Evaluator, rewrite, backup and escalation aliases
must use that gateway too; dispatch fails if their guardrail list is missing. Local regex settings are rejected in proxy mode.
Output is buffered and checked before release; streaming is intentionally not exposed.

## Filters and trusted scope

Fields are scalar string/integer/number/boolean/date. Date values must be quoted `YYYY-MM-DD` strings.
Unknown metadata keys are rejected. Each field explicitly declares allowed operators.
User filters have `{field, op, value}` or `{op: and|or, conditions: [...]}` shape. Nesting is limited to 8 levels.
Qdrant supports numeric/date ranges; string ranges must not be configured for Qdrant.

Mandatory policy AND trusted scope AND user filter is enforced for every search route.
The SDK accepts scope only from the trusted caller. Static API scope is configured server-side; request bodies cannot set it.
Always declare access-controlled metadata fields and `scope_fields`; an empty scope configuration intentionally means a
single shared corpus, not automatic tenant isolation.

## Live database tools

Only approved SELECT templates are supported. CTEs and multiple statements are rejected in this version.
Parameters are typed and bound; extra/missing parameters fail. `source: scope` parameters are filled from trusted identity,
not from a model or user argument. The restricted database role is the security boundary; SQL inspection is only an early check.
Use approved views/RLS for stronger isolation. Limit exposure to only the rows/columns needed.
MySQL/MariaDB session read-only and statement-timeout settings require compatible server versions.
Direct `query_tool` returns approved rows as data; optional answer-generation redaction is applied when rows enter LLM context.

## Adding another integration

Implement the protocols in `types.py`, and register the backend in the lazy adapter factory.
Extend the strict configuration schema and add scope/disabled-feature tests before exposing it.
Custom extraction or scoring logic belongs behind the same typed boundaries. No arbitrary Python modules are imported
from user YAML; adding a new implementation is a developer operation.

See [INTELLIGENT_RAG.md](INTELLIGENT_RAG.md) for the 0.3 decision workflow, independent feature gates and budgets.


## Context and operations (0.4)

New optional sections: `retrieved_text_summary`, `tool_result_summary`, `sessions` (with optional
`summarisation`), `freshness`, `monitoring`, `feedback`, and `api.concurrency`. Evaluation adds
`minimum_scores` and `max_unanswered_rate`. See [CONTEXT_AND_OPERATIONS.md](CONTEXT_AND_OPERATIONS.md)
for all settings and safety/operation boundaries, and `examples/context.yaml` for a complete profile.
All new features default off. `config.schema.json` includes their strict validation schemas.
