# Optional features in 0.2

Add only the sections you need to your main YAML. Every feature below is off unless its `enabled` flag is true.
Unknown keys fail validation, even in disabled sections. Use `rag --config your.yaml validate` before ingestion.
The core still has only two dependencies: Pydantic and PyYAML. LiteLLM handles all remote model calls, including
vision, semantic guardrails, evaluation and stronger-model escalation. Ragas is a separate optional extra with a
larger dependency tree; use the built-in evaluator to keep installation small.

## Retrieval scoring

```yaml
retrieval_scoring:
  enabled: true
  method: sigmoid
  source: retrieval
  slope: 1.0
  midpoint: 0.5
  threshold: 0.6
```

Methods: `raw`, `linear`, `sigmoid`, `llm_relevance`, `custom`. Source is `retrieval` or `reranker` (requires reranking).
`linear` clips `(score-minimum)/(maximum-minimum)` to [0,1]. `sigmoid` uses the specified slope and midpoint.
`llm_relevance` needs a configured `model` alias and consumes one model call per candidate. `custom` needs
`custom_name` registered in the Python SDK. Thresholding runs before retrieval recovery, so low-scoring candidates
can trigger another configured search. Returned hits retain their original backend score alongside the derived score.
These scores are relevance signals, not probabilities of factual correctness; tune against a labelled dataset.

## Answer confidence and stronger-model escalation

```yaml
confidence:
  enabled: true
  method: llm_rubric
  evaluator_model: judge
  aggregation: weighted
  support_weight: 0.8
  min_combined_score: 0.85
escalation:
  enabled: true
  model: advanced
  max_attempts: 1
```

| Method | Meaning |
|---|---|
| `claim_support` | Default: checked supported claims / checked claims; addressed requirements / requirements |
| `llm_rubric` | Judge returns separate support and completeness values in [0,1] |
| `citation_coverage` | Deterministic sentence-citation and question-keyword coverage; no factual verification |
| `custom` | Trusted registered Python function returns an `Assessment` |

`aggregation: all` (default) requires both `min_support_score` and `min_completeness_score` to pass.
`weighted` uses `support_weight*support + (1-support_weight)*completeness >= min_combined_score`.
A stronger answer is checked again. Invalid judge results withhold the answer. Availability fallback and quality
escalation remain separate controls; both use the same LiteLLM gateway and per-request call budget.

Custom functions are registered in Python, never imported from YAML:

```python
from configurable_rag import Config, Rag
from configurable_rag.config import load_config
from configurable_rag.types import Assessment


def score_answer(*, question: str, answer: str, evidence: list[dict]) -> Assessment:
    # Replace with your domain-specific evaluation, returning finite scores in [0,1].
    return Assessment(support=0.9, completeness=0.8)


def score_chunk(*, question: str, hit) -> float:
    return hit.score


rag = Rag(
    load_config("rag.yaml"),
    confidence_scorers={"domain": score_answer},
    retrieval_scorers={"domain": score_chunk},
)
# YAML: method: custom, custom_name: domain
```

## LiteLLM deployment pools

```yaml
routing:
  enabled: true
  strategy: simple-shuffle
  cooldown_seconds: 30
  allowed_failures: 1
models:
  primary:
    deployments:
      - name: region_a
        model: openai/your-model
        api_base_env: REGION_A_URL
        api_key_env: REGION_A_KEY
        weight: 3.0
      - name: region_b
        model: openai/your-model
        api_base_env: REGION_B_URL
        api_key_env: REGION_B_KEY
        weight: 1.0
```

Strategies: `simple-shuffle` (weighted), `least-busy`, `latency-based-routing`, `usage-based-routing`.
Optional `rpm` and `tpm` belong to each deployment. Usage routing should have realistic limits. Optional
`redis_url_env` delegates shared counters/cooldowns to LiteLLM's Redis support. Without it, state is process-local.
Sync operations are supported; asynchronous routing strategies are deliberately not exposed.

Internal SDK retries/fallbacks remain disabled. Enable `retry` and `fallback` explicitly for additional attempts;
a pool alone does not retry a failed request. Deployment names provide stable LiteLLM IDs. Embedding aliases must
remain a single configured deployment to avoid accidentally mixing vector spaces.
The CLI creates a gateway per command; this package's API creates one per request. Persistent load statistics and
cooldowns therefore need a long-lived SDK instance or shared Redis when you use those interfaces.

## Page-by-page PDF extraction

Install `[pdf,llm]` for native text plus remote vision; add `[ocr]` or `[vision]` for local Docling stages.

```yaml
ingestion:
  enabled: true
  file_types: [txt, md, pdf]
  vision_model: vision
  extraction_prompt_file: prompts/extract.txt
  page_routing:
    enabled: true
    stages: [native, remote]
    min_chars: 40
    min_alphanumeric_ratio: 0.35
    max_replacement_ratio: 0.02
    on_low_quality: error
  render_scale: 1.5
  max_image_pixels: 16000000
```

Each page tries stages in order until quality thresholds pass. Stages are `native` (pypdf), `ocr` (Docling RapidOCR),
`vlm` (local Docling model), and `remote` (render PNG with PDFium, send to configured LiteLLM vision alias).
The selected extraction method and original page number are retained on chunks. Remote calls count toward the
same ingestion budget; local native/Docling conversion is bounded by file/page limits and a cooperative deadline.
Heuristics assess text quantity/character quality, not transcription accuracy. `on_low_quality: keep` explicitly
permits the last nonempty result even if below threshold; the default stops ingestion, preserving existing data.

Alternatively, `pdf_mode: remote` sends every page to vision. `pdf_fallback: remote` tries native/selected mode
first and routes low-text pages remotely. Page routing and `pdf_fallback` cannot both be enabled. Pure legacy
Docling native/OCR/VLM modes remain available. Extraction prompt files apply to remote/local VLM stages; native
parsers and OCR do not accept natural-language instructions. Remote mode currently handles PDFs; standalone image
files use explicit local `ocr` or `vlm` mode. Encrypted PDFs and configured size/page limits are rejected.

## Semantic guardrails

Prompts, topics and your own rules are described in [GUARDRAILS.md](GUARDRAILS.md).

```yaml
guardrails:
  enabled: true
  mode: local_rules
  injection_detection:
    enabled: true
    provider: llm
    model: guard
    threshold: 0.5
  content_safety:
    enabled: true
    provider: llm
    model: guard
    policies: ["credential disclosure", "disallowed personal data"]
    threshold: 0.5
```

Built-in classifier prompts use LiteLLM; no extra guardrail library is required. Injection checks apply to questions,
extracted documents, retrieved context and live results. Content checks also apply to generated output. Invalid
classifier decisions block delivery, and blocked content never triggers availability fallback. All segments are
checked. Classifier calls count against the request budget, so configure limits for your document size.

For a local Hugging Face classifier use `provider: transformers`, a repository/path in `model`, and the model's
actual `blocked_labels`. Install `[local-models]`. Token windows are checked without silent truncation. No custom
remote code is loaded. Neither classifier path is a security guarantee: evaluate your selected model and labels.
Existing local regex rules and optional LiteLLM Proxy forwarding are retained. LiteLLM SDK does not automatically
install or execute gateway-only guardrail integrations; those require a configured proxy.

## Parent-section retrieval

```yaml
parent_expansion:
  enabled: true
  mode: section
  max_chunks: 20
  max_chars: 12000
```

Small chunks are searched/scored first, then matched parent sections are fetched with the same filters, tenant scope
and document version. `mode: document` expands the entire source document. Parents are deduplicated and chunks
ordered by their original index. Use `chunking.strategy: structure` for Markdown heading sections; page provenance
also creates page boundaries. Plain text without section markers has one document parent. Oversized parents fail
explicitly instead of silently presenting incomplete context. Overlapping source chunks may repeat boundary text.
Generation still has its separate context budget and reports any final context truncation.

**Migration:** 0.2 changes the index schema fingerprint. Run `init` and re-ingest into the new namespace; existing
0.1 data is retained but not automatically migrated. This ensures parent IDs/order exist for new indexes.

## JSONL batch ingestion

```yaml
bulk_ingestion:
  enabled: true
  max_records: 1000
  max_manifest_bytes: 10485760
  continue_on_error: false
```

Manifest lines:

```jsonl
{"path":"files/handbook.pdf","document_id":"handbook","metadata":{"department":"HR"}}
{"path":"files/process.md","document_id":"process","metadata":{"department":"Operations"}}
```

Paths resolve relative to the manifest; schema/prompt/SQL paths resolve relative to the main YAML. IDs must be
unique within the manifest. Scope comes from the trusted caller, never individual records. Access metadata for all
records is validated before ingestion starts. Batches are sequential and each document receives a fresh budget.
A failure stops the batch unless `continue_on_error` is true; earlier successful documents remain committed.

```bash
rag --config rag.yaml ingest-manifest manifest.jsonl --scope trusted-scope.json
```

## Database rows to the search index

Live SQL is for request-time facts; database ingestion is for copying approved rows into the document index.
Use `examples/db-sync.yaml` and the SQL templates as a starting point. No LLM-generated SQL is executed.

```yaml
db_ingestion:
  enabled: true
  jobs:
    products:
      tool: products_snapshot
      id_column: id
      text_columns: [name, description]
      metadata_columns: {department: department}
      mode: snapshot
      delete_missing: false
```

`tool` names an enabled `live_data.tools` SELECT template. Map each metadata destination to a returned column;
`static_metadata` is also supported. The source database connection is read-only. `delete_missing: true` deletes
previously tracked records absent from a successful complete snapshot of the same job/scope/parameters.

For incremental sync add:

```yaml
      mode: incremental
      watermark_column: change_seq
      watermark_parameter: after_seq
      initial_watermark: 0
      deleted_column: deleted
```

Declare `after_seq` as a request parameter in the tool. The checkpoint supplies it; callers cannot override it.
Use a monotonically increasing integer change sequence, or consistently formatted quoted timestamps. Query with
`change_seq >= :after_seq` and a stable order to replay ties. Return one current row per primary key and retain
boolean/0-or-1 tombstones to propagate deletes. Every changed row must advance its watermark; late/backdated updates
are not detectable with this cursor. Incremental mode rejects `delete_missing`.

The checkpoint is isolated by job, query, endpoint, index, scope and request parameters. It advances only after all
writes/deletes succeed. A failed batch may leave partial index updates; retry safely replays them. No distributed
transaction is claimed. Store the checkpoint on durable local storage and serialize writers to the same records.
Changing query/job/index/endpoint definitions starts a fresh checkpoint; it does not clean up old jobs automatically.

A truncated query is rejected before any writes. There is no hidden pagination: increase `max_rows` (up to 10000)
or split into independently parameterized jobs. Initial snapshot and each incremental result must fit this bound.
Schedule the CLI with your existing scheduler if desired; this package starts no background work.

```bash
rag --config rag.yaml sync-db products --scope trusted-scope.json
```

## Structured answers

```yaml
structured_output:
  enabled: true
  schema_file: schemas/answer.json
  provider_enforcement: false
```

Install `[structured]`. Supply a self-contained JSON Schema whose root is an object. External schema references
are blocked. The system prompt includes the schema and every response is validated locally before delivery.
With `provider_enforcement: true`, LiteLLM also sends `response_format: json_schema`; choose a model/provider
supporting it. Provider rejection is an integration error, never silently downgraded to prompt-only enforcement.
The result includes `structured_output` plus the original serialized `answer`. Citation rules still apply: put
`[S1]` references in text values. Invalid JSON/schema can trigger configured escalation; after all attempts the
status is `invalid_output` and the invalid generated content is withheld.

## Offline evaluation

```yaml
evaluation:
  enabled: true
  engine: builtin
  metrics: [context_precision, context_recall]
  max_cases: 100
```

Dataset lines contain `question`, optional `reference`, and `expected_sources` (the source names returned by retrieval).
See `examples/data/evaluation.jsonl`. Scope is supplied once by the trusted caller.

- Built-in context precision/recall compare unique retrieved source names to expected names. They measure document
  coverage, not chunk-level semantic relevance. Empty retrieval scores zero.
- `answer_exact_match` compares case/whitespace-normalized answers after removing `[S<number>]` citations.
- Built-in `faithfulness` uses the enabled `claim_support` assessment of the final answer.
- Optional `engine: ragas` plus `model: judge` uses real Ragas reference-based context precision/recall and faithfulness.
  Install `[evaluation,llm]`. Ragas and its compatibility dependencies are pinned. The same gateway applies configured
  fallback/retry policy and a fresh bounded judge budget per case. No separate OpenAI client or API key is created.

Ragas evaluation and answer generation may call remote models; "offline" means an explicit dataset evaluation job,
not a guarantee of no network. Built-in retrieval-only evaluation can run entirely locally. Unanswered cases are
reported separately and excluded from metric means; review `scored_cases` alongside the averages. Unexpected
integration failures stop evaluation instead of silently becoming zero scores. Ragas telemetry defaults off.

```bash
rag --config examples/batch-local.yaml init
rag --config examples/batch-local.yaml ingest-manifest examples/data/manifest.jsonl
rag --config examples/batch-local.yaml evaluate examples/data/evaluation.jsonl > report.json
```

SDK equivalents: `rag.ingest_manifest(path, scope=...)`, `rag.sync_database(job, parameters=..., scope=...)`,
`rag.evaluate(dataset, scope=...)`. These administrative operations run through SDK/CLI; they are not filesystem
or ingestion endpoints on the public FastAPI service.
