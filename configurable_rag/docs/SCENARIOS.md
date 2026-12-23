# Configurable RAG YAML scenarios

This guide explains how to run the implemented version 0.4 package in different situations. It accompanies
`Configurable_RAG_Package.zip`. Commands assume that you have extracted the archive and opened its
`configurable_rag` directory. Complete configurations are in `examples/scenarios/`; the existing examples
remain available. The flow and code guide is `RAG_Workflow_Code_and_Audit.docx`.

The implementation audit found the discussed capability groups in the code, with the limits recorded in
`docs/IMPLEMENTATION_AUDIT.md`. The regression suite passes **177 tests**. **16 external integration cases
are skipped** without their service/model/data configuration. This does not establish live-model quality or
production capacity.

## How YAML controls the package

- An optional feature is off when its section is missing or `enabled: false`.
- `enabled: true` activates validation and use of that feature. It does not automatically turn on prerequisites.
- Some settings belong to a parent feature. Metadata declarations, model definitions, limits and SQL tool
  definitions are configuration, not independent switches.
- Unknown keys, duplicate keys, invalid types and missing active model aliases fail validation.
- There is no `extends`, arbitrary `include`, plugin import or implicit merging of YAML profiles.
- Supported external files are `models_file`, `metadata_file`, `tools_file`, prompts, JSON schemas and SQL.
  Model and metadata files replace their inline section; do not define both. A tools file supplements an enabled
  `live_data` section; duplicate tool settings across the two locations are rejected.
- Paths in configuration are resolved relative to the main YAML. CLI input paths are relative to the shell's
  current directory. SQL query paths are also relative to the main YAML, even when declared in `tools_file`.
- Put credentials in environment variables. YAML contains their **variable names**, not their values.
- Quote ISO dates when a setting expects a string. Use ordinary YAML booleans `true` and `false`.

Validate without opening database/model connections:

```bash
rag --config examples/scenarios/02_model_answer.yaml validate
rag schema > config.schema.json
```

Validation checks configuration structure. It does not prove that credentials, model names, SQL tables,
embedding dimensions or service URLs are correct. Some referenced resources are read only when used.

## Installation and model setup

Python 3.12 is the tested runtime. The package allows Python 3.12 and 3.13.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

On Windows, activate `.venv\Scripts\Activate.ps1`. Install only the extras needed for the selected scenario:

| Need | Install from package root |
|---|---|
| Model calls | `python -m pip install '.[llm]'` |
| Qdrant and models | `python -m pip install '.[llm,qdrant]'` |
| Elasticsearch and models | `python -m pip install '.[llm,elasticsearch]'` |
| PostgreSQL or pgvector and models | `python -m pip install '.[llm,postgres]'` |
| MySQL or MariaDB live SQL and models | `python -m pip install '.[llm,mysql]'` |
| SQLite live SQL | `python -m pip install '.[live]'` |
| PDF page extraction with remote vision | `python -m pip install '.[llm,pdf]'` |
| Docling formats or OCR or local vision | Select `.[documents]`, `.[pdf,ocr]`, or `.[pdf,vision]` |
| API and models | `python -m pip install '.[llm,api]'` |
| JSON schema validation | `python -m pip install '.[structured]'` |
| Local embedding or reranking | `python -m pip install '.[local-models]'` |
| Optional Ragas evaluation | `python -m pip install '.[llm,evaluation]'` |

The core has two direct dependencies: Pydantic and PyYAML. LiteLLM handles model access. LangChain-related
packages are pulled in by the optional Ragas compatibility set; they are not the pipeline orchestrator.
`pyproject.toml` declares version ranges; `constraints-tested.txt` records the tested environment snapshot.
That snapshot includes transitive packages and is not a requirement to install every library.

The scenario profiles reference `examples/models.yaml`. For an OpenAI-compatible model endpoint, set these
in your own shell, using actual values:

```bash
export PRIMARY_MODEL='openai/your-served-model-name'
export PRIMARY_URL='http://localhost:8200/v1'
export PRIMARY_KEY='your-endpoint-key'
```

For enabled evaluation/summary/guard features, set `JUDGE_MODEL`, `JUDGE_URL`, `JUDGE_KEY`. Embeddings use
`EMBEDDING_MODEL`, `EMBEDDING_URL`, `EMBEDDING_KEY`. Fallback and escalation use the `BACKUP_*` and
`ADVANCED_*` variables. The model serving stack is outside this package. You can point aliases to the same
endpoint when appropriate, though a judge or escalation model need not be the generation model.

## Choose a complete scenario

| File in examples/scenarios | Use it for | External requirement |
|---|---|---|
| `01_local_search.yaml` | Local text ingestion and keyword retrieval | None |
| `02_model_answer.yaml` | Answers with citations over local documents | Primary model |
| `03_qdrant_vector.yaml` | Semantic search with Qdrant | Qdrant, embedding and primary models |
| `04_elasticsearch_hybrid.yaml` | Keyword plus vector search in Elasticsearch | Elasticsearch 8.x, embedding and primary models |
| `05_pgvector_hybrid.yaml` | Hybrid search in PostgreSQL | PostgreSQL with vector extension, embedding and primary models |
| `06_filtered_search.yaml` | Tenant and metadata rules | Primary model for ask only |
| `07_quality_and_fallback.yaml` | Guards, scoring, fallback and escalation | Primary, judge, backup and advanced models |
| `08_intelligent_retrieval.yaml` | Planning, evidence checking and follow-up search | Primary and judge models |
| `09_live_sql.yaml` | Current values from approved SQL | PostgreSQL view and primary model for ask |
| `10_pdf_ingestion.yaml` | Native PDF extraction with remote vision fallback | PDF extra and vision-capable primary model |
| `11_session_and_compression.yaml` | Follow-up questions and shorter document context | Primary and judge models |
| `12_service_and_feedback.yaml` | API, bounded workers, sessions, metrics and feedback | API key, primary and judge models |
| `13_freshness.yaml` | Current approved document candidates | Required timestamp/authority metadata |
| `14_structured_answer.yaml` | Locally validated JSON answers | Primary model and structured extra |
| `15_evaluation.yaml` | Dataset evaluation with pass/fail thresholds | Primary and judge models and reviewed cases |

Each file is complete. All 15 files have been parsed through `load_config`; this is not a live-service test.
Changing embeddings, metadata schema or index-affecting settings may select a different index fingerprint.
Initialize and ingest for the chosen profile. Do not expect an index created for another configuration to
be reused automatically.

## Scenario 1 Local retrieval without a model

`01_local_search.yaml` enables storage, ingestion and keyword retrieval. Generation, embeddings, guards,
scoring, sessions and summarisation remain off. This is the smallest runnable starting point.

```bash
rag --config examples/scenarios/01_local_search.yaml init
rag --config examples/scenarios/01_local_search.yaml ingest examples/data/policy.md
rag --config examples/scenarios/01_local_search.yaml retrieve 'annual leave'
```

The output contains chunks, scores, source names and metadata. Calling `ask` with this profile fails because
generation is disabled. Keyword scores depend on the backend and are not universal confidence percentages.

## Scenario 2 A basic document question answering service

`02_model_answer.yaml` adds the model file and generation:

```yaml
models_file: ../models.yaml
generation:
  enabled: true
  model: primary
```

Run `init` and `ingest` with this profile, then:

```bash
rag --config examples/scenarios/02_model_answer.yaml ask 'How many annual leave days do employees receive?'
```

Retrieved chunks become numbered evidence such as `S1`. The model answers using that evidence, and default
citation validation checks referenced IDs. There is no extra answer-quality judge unless `confidence` is enabled.
The response includes `status`, `answer`, `sources`, model information and a request trace.

## Scenario 3 Choose a search database and strategy

Files 03–05 show Qdrant vector, Elasticsearch hybrid and pgvector hybrid profiles. Set their connection variable:
`QDRANT_URL`, `ELASTIC_URL` or `PGVECTOR_URL`. For pgvector, use a SQLAlchemy psycopg connection URL such as
`postgresql+psycopg://user:password@host/database`; grant only required privileges in your deployment.

For example, the Elasticsearch profile enables:

```yaml
storage:
  enabled: true
  backend: elasticsearch
  connection_env: ELASTIC_URL
  namespace: scenario_chunks
embeddings:
  enabled: true
  provider: litellm
  model: embedding
  dimensions: 384
retrieval:
  enabled: true
  strategy: hybrid
  candidate_count: 20
  top_k: 3
```

`384` is an example; set the exact dimension returned by your embedding endpoint. Keyword search uses words,
vector search uses embedding similarity, and hybrid combines the two rankings through reciprocal rank fusion.
`candidate_count` controls the initial candidate pool; `top_k` limits final hits before optional expansion.
If authentication is needed, Qdrant/Elasticsearch support `storage.api_key_env`. No model is needed for
keyword retrieval alone. Vector/hybrid ingestion and retrieval must use the same embedding space.

## Scenario 4 Tenant separation and metadata filtering

`06_filtered_search.yaml` defines a required `tenant_id`, document metadata, and a mandatory approved-only
filter. The scope comes from the trusted caller; the model never chooses it.

```bash
rag --config examples/scenarios/06_filtered_search.yaml init
rag --config examples/scenarios/06_filtered_search.yaml ingest examples/data/policy.md \
  --scope examples/scenarios/scope.json --metadata examples/scenarios/metadata.json
rag --config examples/scenarios/06_filtered_search.yaml retrieve 'leave' \
  --scope examples/scenarios/scope.json --filters examples/scenarios/filter.json
```

The sample metadata describes HR, approved status and year 2026. The sample filter asks for HR records from
2025 onward. Mandatory policy, trusted scope and request filters are combined; request filters cannot relax
the other two. Supported operators are `eq`, `in`, `gt`, `gte`, `lt`, `lte`, with nested `and`/`or` groups.
Allowed operators must be declared for each field. Qdrant string range filters are rejected.

## Scenario 5 Quality controls and model alternatives

`07_quality_and_fallback.yaml` enables chunk relevance scoring, input/evidence safety checking, answer
assessment, retry, availability fallback and stronger-model escalation.

```yaml
confidence:
  enabled: true
  method: claim_support
  evaluator_model: judge
  min_support_score: 0.85
  min_completeness_score: 0.8
fallback:
  enabled: true
  models: {primary: [backup]}
escalation:
  enabled: true
  model: advanced
  max_attempts: 1
```

Fallback handles eligible timeout/rate-limit/service failures. Escalation handles an answer that fails quality
or citation checks and assesses the revised answer again. The package owns these bounded loops and dispatches
through LiteLLM Router; hidden SDK retries/fallbacks are disabled. Embeddings do not fall back to another model
space. A guardrail rejection is never bypassed through availability fallback.

Chunk scoring options are `raw`, `linear`, `sigmoid`, `llm_relevance`, and `custom`. Answer scoring options are
`claim_support`, `llm_rubric`, `citation_coverage`, and `custom`. Custom functions must be registered in trusted
Python code, then selected by name in YAML. Scores are diagnostics; they are not calibrated correctness probabilities.
`limits.max_total_model_calls` includes summaries, guards, retries, checking and escalation, so enable only useful steps.

Optional LiteLLM deployment routing belongs under `routing`. `examples/advanced.yaml` shows multiple deployments.
Strategies are `simple-shuffle`, `least-busy`, `latency-based-routing` and `usage-based-routing`. Their usefulness
must be measured with your actual deployments. Redis-backed shared routing configuration exists but was not live-tested.

## Scenario 6 Guardrails through the SDK or a Proxy

The quality scenario uses our local guardrail code and calls a configured judge through the LiteLLM SDK:

```yaml
guardrails:
  enabled: true
  mode: local_rules
  injection_detection: {enabled: true, provider: llm, model: judge}
  content_safety:
    enabled: true
    provider: llm
    model: judge
    policies: [credential disclosure]
```

Regex blocking/redaction can also be configured. A `provider: transformers` semantic classifier is an optional
local-model alternative. These features do not require an independent guardrail orchestration library.

`mode: litellm_proxy` instead forwards the configured policy names in each active model's `guardrails` list to
your deployed Proxy endpoint. Those policies must actually exist there. Installing the SDK does not provide
all Proxy-specific integrations locally. The current package does not embed every LiteLLM platform feature.

## Scenario 7 Intelligent retrieval

`08_intelligent_retrieval.yaml` adds three steps:

```yaml
planning: {enabled: true, model: primary, timezone: Asia/Kolkata}
evidence_check: {enabled: true, model: judge}
followup_retrieval: {enabled: true, max_rounds: 2, max_queries_per_round: 2}
```

The planner splits the question into requirements and chooses searches or approved SQL tools. The checker
compares the assembled evidence with those requirements and the full question. If evidence is missing, it can
request a limited number of targeted document searches. It can also ask for clarification or withhold an answer.
Follow-up rounds do not invent or execute SQL. `planning` and `live_data.auto_route` are mutually exclusive.
Explicit SDK/CLI tool calls take precedence over model-selected tools.

## Scenario 8 Live SQL and mixed document answers

`09_live_sql.yaml` is a live-only profile. It does not require vector storage. The SQL template is supplied in
`examples/queries/production.sql`; you must provide the matching approved view and read-only database account.

```bash
rag --config examples/scenarios/09_live_sql.yaml tool production \
  --scope examples/scenarios/scope.json --parameters examples/scenarios/parameters.json
rag --config examples/scenarios/09_live_sql.yaml ask 'What was production for plant 7 on 2026-09-28?' \
  --scope examples/scenarios/scope.json --tools examples/scenarios/tools.json
```

The first command returns rows directly; the second turns them into a cited answer. Tenant parameters are bound
from trusted scope, and plant/date parameters are validated and bound from the explicit request. The model does
not generate arbitrary SQL. Row limits, read-only transactions and timeouts constrain execution. MySQL/MariaDB
uses `dialect: mysql`; SQLite uses `dialect: sqlite` with its SQLAlchemy URL.

For mixed document and live answers, combine the enabled `live_data` settings from this profile with scenario 08's
storage/retrieval configuration in one YAML. Retain valid metadata scope and query paths. Or start with the existing
`examples/context.yaml`. Use planning for model tool selection; leave `auto_route` off in that case.
If a required live query fails, the request stops instead of answering its live portion from stale documents.

To shorten a large result used by `ask`, add:

```yaml
tool_result_summary:
  enabled: true
  model: judge
  trigger_chars: 6000
  max_input_chars: 60000
  max_output_chars: 4000
```

This selects complete original rows, preserves provenance and marks incomplete selection. Originals are returned
separately. It does not calculate aggregates, rewrite numeric values or create a prose history of tool execution.
Direct tool calls still return their original bounded results. For totals/counts, supply an approved aggregate SQL query.

## Scenario 9 PDFs and other file types

`10_pdf_ingestion.yaml` tries native text extraction, then sends unreadable pages to a vision-capable model.
The primary alias must support image input for this scenario; alternatively add a separate vision alias and use it.

```yaml
ingestion:
  enabled: true
  file_types: [txt, md, pdf]
  vision_model: primary
  page_routing:
    enabled: true
    stages: [native, remote]
    min_chars: 40
```

Run `init` then `ingest /path/to/document.pdf` using this profile. Only pages that fail configured quality checks
need the next extractor. Increase call/time budgets for many pages rather than assuming one PDF equals one call.
Other page stages are `ocr` and `vlm`, with the appropriate extras and local model assets. Existing `examples/pdf.yaml`
shows more settings. Default PDF conversion outside the explicit page router uses Docling; the `pdf` extra alone
is sufficient for the native/remote page-router path, not every PDF workflow.

The implemented file allowlist is TXT, Markdown, PDF, DOCX, PPTX, HTML, CSV, XLSX, PNG and JPG. Office/web/image
formats route through Docling. PNG/JPG require an explicitly selected OCR/VLM mode. This is a supported set,
not an extractor for every file format. Real Docling OCR/VLM execution remains an external validation step.

## Scenario 10 Choose chunking and improve retrieved context

Replace `ingestion.chunking` in your chosen profile with one variant:

| Strategy | Example settings | Meaning |
|---|---|---|
| Recursive | `{strategy: recursive, size: 1000, overlap: 100}` | Split text around boundaries, within character size |
| Structure | `{strategy: structure, size: 1000, overlap: 100}` | Retain Markdown sections, then split long sections |
| Token | `{strategy: token, size: 256, overlap: 32, tokenizer: your-tokenizer}` | Split by tokens using a local tokenizer |
| Semantic | `{strategy: semantic, size: 1000, overlap: 0, semantic_threshold: 0.65}` | Group adjacent units using embedding similarity |

Token chunking requires the tokenizers extra and a real tokenizer identifier/path. Semantic chunking requires enabled
embeddings and zero overlap. Its size bound is still characters. Re-ingest documents after changing chunking.

Optional reranking uses a local CrossEncoder (`reranking.enabled` and `reranking.model`). Parent expansion is:

```yaml
parent_expansion: {enabled: true, mode: section, max_chunks: 20, max_chars: 12000}
```

It fetches surrounding chunks from the same document version and scope. Oversized parents cause a controlled error;
they are not silently treated as complete. `mode: document` expands the document instead of its section.

## Scenario 11 Summaries and conversation context

`11_session_and_compression.yaml` enables document compression and scoped conversations. Document summarisation
selects exact original passages. Original text stays available in `original_sources`, outside the LLM context.

```yaml
sessions:
  enabled: true
  path: data/sessions.db
  scope_fields: [tenant_id, user_id]
  rewrite_model: primary
  ttl_seconds: 3600
  recent_turns: 4
  max_history_chars: 16000
  summarisation: {enabled: true, model: judge, max_output_chars: 3000}
```

```bash
rag --config examples/scenarios/11_session_and_compression.yaml init
rag --config examples/scenarios/11_session_and_compression.yaml ingest examples/data/policy.md --scope examples/scenarios/scope.json
rag --config examples/scenarios/11_session_and_compression.yaml ask 'What is the annual leave allowance?' --scope examples/scenarios/scope.json --session-id chat-1
rag --config examples/scenarios/11_session_and_compression.yaml ask 'Who approves it?' --scope examples/scenarios/scope.json --session-id chat-1
```

The second question is resolved using recent turns and any older rolling summary, then fresh retrieval runs.
History is not factual source evidence. Sessions persist in SQLite; TTL and per-session leases prevent stale reuse
and concurrent overwrites. Omit `session_id` for a stateless call. Disable nested `summarisation` to keep a recent-turn
window without generating older-turn summaries. Character bounds may trim oversized history, with trace events.
Use `delete-session chat-1 --scope ...` to remove a session.

## Scenario 12 API operation and feedback

`12_service_and_feedback.yaml` adds persistent answer metrics, feedback capture and a bounded worker pool.

```yaml
api:
  enabled: true
  api_key_env: RAG_API_KEY
  trusted_scope: {tenant_id: company-a, user_id: demo-user}
  concurrency: {enabled: true, max_requests: 4}
monitoring: {enabled: true, path: data/monitoring.db, retention_days: 30}
feedback: {enabled: true, path: data/feedback.db, retention_days: 30}
```

Initialize and ingest with the profile and its scope before serving. Set `RAG_API_KEY` locally, then:

```bash
rag --config examples/scenarios/12_service_and_feedback.yaml serve
curl http://127.0.0.1:8000/ask \
  -H "Authorization: Bearer $RAG_API_KEY" -H 'Content-Type: application/json' \
  -d '{"question":"How much annual leave?","session_id":"chat-1"}'
```

CLI commands perform one operation and exit; FastAPI is a running HTTP service. Both call the same `Rag` methods.
The API supports authenticated retrieval, asking, tools, metrics, feedback and session deletion only when those
features are enabled. It does not expose file uploads or server filesystem paths for ingestion.

Workers reuse their clients; excess requests receive 429 with `Retry-After`. Capacity is per server process and
local model memory can be duplicated across workers. It is not evidence that a chosen model supports that throughput.
The supplied API key represents the fixed `trusted_scope`. Dynamic per-user authentication is not implemented;
use an authentication adapter supplying verified scope or separate deployments. Never accept arbitrary user scope
as proof of authorization.

Metrics cover `ask` latency, status, reported tokens, calls, retrieval failures, tools, escalation and abstention.
They exclude standalone retrieval/tool requests and API admission rejections. Monitoring stores no question text.
Feedback explicitly persists the resolved question so a reviewer can build an evaluation case.

Use the returned `request_id` in feedback JSON:

```json
{"request_id":"ID-FROM-ANSWER","rating":"unhelpful","comment":"Check the newer policy","reference":"Employees receive 22 days.","expected_sources":["new-policy.txt"]}
```

Submit with `rag ... feedback feedback.json --scope ...`; after human review, use `approve-feedback ID`, then
`export-feedback reviewed.jsonl`, each with the same scope. Or submit through authenticated `POST /feedback`.
Only approved corrections are exported. Editing a correction revokes its approval. Approval/export are SDK/CLI
operations, not public API routes. Existing export files are not overwritten.

## Scenario 13 Freshness and authoritative sources

`13_freshness.yaml` requires `updated_at`, `policy_id` and `authority` metadata at ingestion. Supply an actual ISO
update date/time, a stable policy identifier, and `approved` or `draft`. Candidate records older than 365 days or
with future dates are excluded. Missing/invalid metadata is excluded by default.

Within the same policy group, the configured authority order takes priority, then the newest timestamp. This
operates only on retrieved candidates; it does not prove a newer version is absent elsewhere in the index.
Use correct ingestion metadata and replacement/sync of outdated documents. It does not establish freshness of
live business data merely from query execution time.

## Scenario 14 Structured output

`14_structured_answer.yaml` uses `examples/schemas/answer.json`. The generated object must pass local JSON schema
validation, and text fields must retain required citations. `provider_enforcement: true` also sends the schema
to a provider that supports that response format. Local validation still runs. External JSON schema references
are not fetched. A configured quality escalation can retry an invalid answer.

## Scenario 15 Evaluation and regression gates

Initialize/ingest the example policy with `15_evaluation.yaml`, then:

```bash
rag --config examples/scenarios/15_evaluation.yaml evaluate examples/scenarios/evaluation.jsonl
```

This uses a **synthetic example**, not a production gold dataset. The profile evaluates context precision,
context recall and claim support. Scores below `minimum_scores`, too many unanswered requests, missing scores,
fail the configured gates; CLI exit code is 1. An empty or invalid dataset is rejected as an input error
(exit 2). Successful evaluation exits 0.

A dataset record contains `question`, optional `reference`, `expected_sources`, and optional `expected_status`.
Reference/source requirements depend on selected metrics. Built-in context precision/recall compare source filenames;
they are not human relevance judgements per chunk. Faithfulness uses the configured claim-support assessor.
`engine: ragas` uses the optional pinned Ragas metric stack through the same gateway.

For actual services/data, use `scripts/run_integration.py` with selected targets, following `integration/README.md`.
The `context` target checks real-model compression and sessions on isolated synthetic evidence; `gold-evaluation`
checks your provided reviewed cases against your configured corpus. Missing settings fail explicitly selected targets.

## Batch ingestion and database sync

Use existing `examples/batch-local.yaml` for JSONL manifests. The manifest can contain per-file paths, metadata and document IDs; see `examples/data/manifest.jsonl`. Run `ingest-manifest` after `init`.

Use `examples/db-sync.yaml` for snapshot or incremental database ingestion. It includes parameterized SQL templates,
watermarks, checkpoints, and tombstones. Run `sync-db JOB --scope ...`. Choose one sync job per corpus as documented
in that example; its two jobs use separate document IDs. A truncated SQL batch is rejected before writes. There is no
automatic pagination or scheduler: bound the source query or partition jobs explicitly and schedule invocation externally.

## Common combinations and mistakes

| Goal or mistake | Correct configuration or action |
|---|---|
| Retrieval without generation | Enable storage/retrieval, call `retrieve` |
| Vector search without embeddings | Enable embeddings and set matching dimensions |
| Follow-up search | Enable evidence checking and retrieval first |
| Planning plus legacy auto routing | Enable one of planning or `live_data.auto_route` |
| Low answer quality | Enable confidence and escalation |
| Model availability failures | Enable explicit retry/fallback; does not handle policy rejection |
| Session summary while sessions are off | Enable the parent sessions feature or disable its nested summarisation |
| Same SQLite file for all state | Give sessions, monitoring and feedback separate paths |
| Arbitrary custom function in YAML | Register a trusted Python scorer and reference its name |
| Need all features at once | Review budgets and costs; start from only the required scenarios |

The practical operating guide is `docs/CONTEXT_AND_OPERATIONS.md`. The full setting schema is
`docs/config.schema.json`. The audit records implementation boundaries, tests and what still needs validation.
