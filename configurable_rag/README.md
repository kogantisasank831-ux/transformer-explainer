# Configurable RAG

**New here? Read [START_HERE.md](START_HERE.md).** Open `setup.html`, choose your parts, download the settings, run `start.py`.

A reusable Python package where every part is a choice. Settings are in the folder `config`, one file for each part, and
passwords and keys in `.env`. See [docs/ENV.md](docs/ENV.md). One `rag.yaml` file works too.

MIT licence, see [LICENSE](LICENSE): use it, change it and share it, also in commercial projects.

One part is always on: **PostgreSQL** keeps the chat history, token counts, response times and audit trail.
Answers come from SQL, from a few files, or from document search; only the last one needs ingestion. See
[docs/SOURCES.md](docs/SOURCES.md).
Search database, model, document, and API dependencies are extras.

## Scenario guide and implementation review

Use [YAML scenarios](docs/SCENARIOS.md) for 15 complete profiles, commands, dependencies and common combinations.
Read [implementation audit](docs/IMPLEMENTATION_AUDIT.md) for what is implemented, its boundaries and validation gaps.
The accompanying `docs/RAG_Workflow_Code_and_Audit.docx` explains the flow and code in plain language.

## Start here: PostgreSQL, no model required

Python 3.12 is the tested runtime. Use your own PostgreSQL (tested on 17), or start one with Docker. From this directory:

```bash
docker run -d --name rag-postgres -e POSTGRES_PASSWORD=change-me -p 127.0.0.1:5432:5432 pgvector/pgvector:pg17
export RAG_POSTGRES_URL=postgresql://postgres:change-me@localhost:5432/postgres
python -m venv .venv
source .venv/bin/activate
python -m pip install .
rag --config examples/local.yaml validate
rag --config examples/local.yaml init
rag --config examples/local.yaml ingest examples/data/policy.md --metadata examples/data/metadata.json
rag --config examples/local.yaml retrieve "How many days of annual leave?"
rag --config examples/local.yaml retrieve "annual leave" --filters examples/data/filter.json
rag --config examples/local.yaml audit --limit 5
```

Windows: activate with `.venv\Scripts\Activate.ps1` and set the address with `$env:RAG_POSTGRES_URL = "..."`. This demo returns real retrieved chunks and BM25 scores;
it does not simulate an LLM answer. The small SQLite backend is included to make evaluation easy.

## PostgreSQL tracking (0.5)

Every question, answer, search, live query, ingestion and deletion is recorded in PostgreSQL, including failed
ones. Several servers can share the same chats. The tables are created and upgraded automatically.
See [docs/TRACKING.md](docs/TRACKING.md) for the tables, settings, retention and privacy options.

Answers run as a LangGraph workflow. A question that was stopped by a crash or an outage continues after its last
finished step with `rag resume`; see [docs/WORKFLOW.md](docs/WORKFLOW.md).

## Intelligent retrieval (0.3)

Optional question planning, pre-answer evidence checks and bounded follow-up searches are now available.
Use `examples/intelligent.yaml`; see [docs/INTELLIGENT_RAG.md](docs/INTELLIGENT_RAG.md) for behavior, limits and statuses.
All three features default off and reuse LiteLLM.

## Context and operations (0.4)

Optional retrieved-text and tool-result compression, persistent sessions with rolling summaries, document
freshness/authority rules, bounded API workers with reused clients, persistent answer metrics, reviewed
feedback export, and evaluation quality gates are now implemented. No new dependencies were added.
See [docs/CONTEXT_AND_OPERATIONS.md](docs/CONTEXT_AND_OPERATIONS.md) and `examples/context.yaml`.
Original compressed evidence is returned separately for inspection. Live validation still requires your services/data.

## What is included

| Capability | Implementation |
|---|---|
| YAML validation | Unknown fields, duplicate keys, bad types, missing dependencies, and undefined active model aliases fail clearly |
| Search databases | Qdrant, Elasticsearch 8.x, PostgreSQL/pgvector, MariaDB 11.8; SQLite reference backend |
| Retrieval | Keyword, vector, hybrid with reciprocal rank fusion; optional local reranking |
| Without ingestion | SQL alone, or a folder of files that `rag convert` turns into Markdown and the model reads whole |
| Extraction | Strict UTF-8 TXT/Markdown; optional Docling for PDFs and supported Office/web/image formats |
| PDF modes | Native, OCR, local VLM, remote vision via LiteLLM; per-page quality routing and extraction prompts |
| Chunking | Recursive character, model-token, Markdown structure, semantic paragraph grouping |
| Access | [Lists of people](docs/ACCESS.md) who may see each document, checked before every search |
| Metadata | Typed fields and lists, eq/in/ranges, nested AND/OR, mandatory filters, trusted tenant scope |
| Model calls | LiteLLM multi-deployment routing, cooldowns and explicit bounded retry/fallback policy |
| Confidence | Selectable retrieval scoring, answer assessment and weighted thresholds; custom scorer registry |
| Retries | Optional: [search again](docs/RETRIES.md) when results score too low, and write again when the answer fails its check; up to three times each |
| Live data | Your own read-only SQL queries, [SQL that the AI writes](docs/SQL.md) for listed tables, or both; PostgreSQL, MySQL/MariaDB |
| Routing | Explicit tool calls, or separately enabled model selection of approved tools |
| Question routes | Optional: SQL, documents, the model's own knowledge or your own routes; see [docs/ROUTING.md](docs/ROUTING.md) |
| Chat page and streaming | Optional: try it in the browser, and see answers while they are written; see [docs/STREAMING.md](docs/STREAMING.md) |
| Guardrails | On the question, after retrieval, on the answer, or none: pattern rules, personal data, topic, injection and content checks, your own rules with [your own prompts](docs/GUARDRAILS.md), optional LiteLLM Proxy |
| Intelligent decisions | Question decomposition, approved source/tool selection, clarification, evidence coverage/conflict checks and bounded targeted retrieval |
| Additional options | Parent expansion, JSONL manifests, snapshot/incremental DB ingestion, JSON-schema output, built-in/Ragas evaluation |
| Interfaces | Python SDK, argparse CLI, authenticated optional FastAPI service |
| Operations | Source/page/version provenance, deterministic IDs, replace/delete, structured logs, request traces |

A full tested environment snapshot is in `constraints-tested.txt`. It covers the tested core/service extras,
not the unexecuted document/local-model stacks. Use `pip install -c constraints-tested.txt ...` for those tested extras.

See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) for every feature and [docs/VALIDATION.md](docs/VALIDATION.md)
for exactly what was tested. [docs/FEATURES.md](docs/FEATURES.md) has the new YAML options and commands. `docs/config.schema.json` is generated from the implementation.

## Choose only the dependencies you need

```bash
pip install '.[llm,elasticsearch]'     # remote models + Elasticsearch
pip install '.[llm,qdrant]'            # remote models + Qdrant
pip install '.[llm,postgres]'          # remote models + pgvector/PostgreSQL
pip install '.[sql]'                  # checks SQL that the AI writes
pip install '.[mysql]'                # live MySQL/MariaDB queries, MariaDB document search
pip install '.[documents]'            # Docling standard document conversion
pip install '.[ocr]'                  # explicitly add RapidOCR
pip install '.[pdf,llm]'              # native PDF + remote vision extraction
pip install '.[structured]'           # JSON-schema output validation
pip install '.[evaluation,llm]'       # optional Ragas evaluation (larger dependency tree)
pip install '.[vision]'               # explicitly add local Docling vision models
pip install '.[local-models]'         # local embeddings, semantic chunking, CrossEncoder reranking
pip install '.[api]'                  # FastAPI + Uvicorn
pip install '.[dev]'                  # tests/build/lint
```

These are integration clients, not database servers. Heavy ML dependencies are not installed by the core.
Local models and Docling may download model weights on first use. Model licenses/hardware depend on the selected model.
The synchronous live-SQL implementation uses **PyMySQL** rather than asyncmy, keeping one sync pipeline usable from CLI,
SDK and FastAPI worker threads. No additional orchestration framework is needed.

## Batch ingestion and local evaluation

```bash
rag --config examples/batch-local.yaml init
rag --config examples/batch-local.yaml ingest-manifest examples/data/manifest.jsonl
rag --config examples/batch-local.yaml evaluate examples/data/evaluation.jsonl
```

`examples/advanced.yaml` shows the optional model features; `examples/db-sync.yaml` shows database ingestion.
For upgrading from 0.1, run `init` and re-ingest: the new schema uses a separate index fingerprint.

## Enable actual RAG

1. Start your selected search database and model endpoints.
2. Copy `examples/rag.yaml`, `models.yaml`, and `metadata.yaml` together.
3. Set the environment variables referenced by the model aliases actually used.
4. Match `embeddings.dimensions` to the embedding model.
5. Run `validate`, then `init`, then ingest your documents.

A `.env` file next to the YAML file is loaded automatically. `examples/.env.example` lists the names these examples use.
For an OpenAI-compatible vLLM endpoint, `PRIMARY_MODEL=openai/<served-model-name>` and
`PRIMARY_URL=http://your-server:8200/v1`. For a provider such as Gemini, use its LiteLLM model identifier and
API key environment reference; omit `api_base_env` when using the provider's standard endpoint.

Example metadata for the full template:

```json
{"department":"HR","document_date":"2026-09-27"}
```

Pass trusted scope separately: `{"tenant_id":"example-company"}`.

```bash
rag --config examples/rag.yaml init
rag --config examples/rag.yaml ingest handbook.pdf --metadata handbook-metadata.json --scope examples/data/scope.json --document-id handbook
rag --config examples/rag.yaml ask "What is the leave policy?" --scope examples/data/scope.json
```

Use a stable `--document-id` to replace a document. Otherwise the filename is the document key; filenames must then
be unique within a tenant. Re-ingestion is idempotent in stored results, but intentionally performs extraction/embedding
again (there is no hidden cache). Failed extraction/embedding leaves the previous stored document intact.

```bash
rag --config examples/rag.yaml delete handbook --scope examples/data/scope.json
```

## Use from another Python application

```python
from configurable_rag import Rag, Condition

with Rag.from_yaml("rag.yaml") as rag:
    result = rag.ask(
        "What is the leave policy?",
        filters=Condition(field="department", value="HR"),
        scope={"tenant_id": authenticated_user.tenant_id},
    )
    print(result.status, result.answer)
```

The caller is responsible for authenticating `authenticated_user`. Never construct `scope` from the question,
LLM-generated arguments, or an untrusted request field. Returned statuses include `answered`,
`insufficient_evidence`, `not_assessed`, `source_unavailable`, `needs_clarification`, `invalid_output`, `invalid_plan`, `cut_off`, and `budget_exhausted`.
Blocked policies raise `GuardrailBlocked` and are not retried against another model.

## Live data

`examples/live.yaml` and `examples/queries/production.sql` show the complete configuration. SQL files are
trusted developer-authored templates, not user-supplied SQL. Credentials must belong to a restricted read-only role
with access only to approved tables/views. The code also enters a read-only transaction and applies a query timeout.

```python
from configurable_rag import Rag

with Rag.from_yaml("examples/live.yaml") as rag:
    result = rag.query_tool(
        "production",
        {"plant_id": 4, "production_date": "2026-09-27"},
        scope={"tenant_id": "example-company"},
    )
```

For combined document and live answers, merge the `live_data` block into your RAG YAML, then supply
`tool_calls=[ToolCall(name="production", parameters={...})]` to `ask`. Alternatively set
`live_data.auto_route: true` and `router_model: primary`. The model may choose from approved tools only.
Missing identifiers should cause clarification; validation remains authoritative.

Live results include query/tool name, source, fetch timestamp, duration, rows, and truncation status.
Fetch time is not a guarantee of business-data freshness; query the underlying update timestamp when needed.
A required SQL failure stops a combined answer; old documents are never silently substituted.
An empty result is evidence of no matching returned rows, not proof that a numeric value is zero.

## Run the optional API

```bash
pip install '.[api]'
export RAG_API_KEY='your-long-random-key'
rag --config examples/api.yaml serve
```

`examples/api.yaml` reads the same SQLite demo index after the local ingestion quickstart. Enabled routes:
`GET /health`, `POST /retrieve`, `POST /ask`, `POST /requests/{id}/resume`, `POST /tools/{name}`, `GET` and `DELETE /sessions/{id}`. With
`api.documents.enabled`, also `POST /documents`, `POST /documents/upload` and `DELETE /documents/{id}`; see
[docs/INGESTION.md](docs/INGESTION.md). With `streaming.enabled`, also `POST /ask/stream`; see
[docs/STREAMING.md](docs/STREAMING.md). Routes for disabled capabilities do not exist.
All application endpoints require `Authorization: Bearer <key>`.

```bash
curl http://127.0.0.1:8000/retrieve \
  -H "Authorization: Bearer $RAG_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"question":"annual leave"}'
```

This initial API uses a deployment-level API key and optional static `api.trusted_scope`. For multiple tenant users,
embed the SDK behind your existing identity layer and derive scope from verified identity. The API never accepts client
scope in a request body; with [lists of people](docs/ACCESS.md), your server names the person in a header. It opens a path
only inside the documents folder. There is no job queue. The [chat page](docs/STREAMING.md) is only for trying things out on your own computer.
It creates an isolated pipeline per request; use remote model endpoints for efficient API serving. Local model reuse/pooling
across API requests requires application lifecycle integration.

## Podman / Docker

```bash
podman build -f Containerfile --build-arg EXTRAS=api,llm,elasticsearch -t configurable-rag .
podman run --rm -p 8000:8000 \
  --env-file /absolute/path/runtime.env \
  -v /absolute/path/config:/config:ro \
  -v /absolute/path/data:/data \
  configurable-rag --config /config/rag.yaml serve
```

Enable `api` in that YAML and set `api.host: 0.0.0.0` inside the container. Ensure mounted data is writable by UID 10001.
For SQLite use an absolute `/data/...` path in config. Existing DB/model services remain external; their endpoints
must be reachable from the container. Image build and external services must be validated in your environment.

## Tests

See [docs/FEATURE_LIST.md](docs/FEATURE_LIST.md) for the simple feature inventory and
[integration/README.md](integration/README.md) to run real database/model tests on your server.
The standard run skips unconfigured integrations; `scripts/run_integration.py` fails for missing selected settings.


```bash
pip install '.[dev,llm,qdrant,postgres,elasticsearch,api,live,pdf,structured,evaluation]'
pytest -q
ruff check src tests
```

The tests include a real LiteLLM client talking to a loopback HTTP fixture and a real Qdrant embedded client.
They use no paid LLM API. The live SQL fixture uses SQLite. See the validation report for external-server gaps.

## Operational boundaries

- See [CHANGELOG.md](CHANGELOG.md) for changes and upgrade steps.
- This is a functional 0.8 package, not a claim of production certification or universal connector compatibility.
- PostgreSQL and MariaDB vector search uses an approximate HNSW index above 10,000 permitted rows and an exact comparison below that;
  set `storage.vector_index: exact` to always compare every row. Its lexical path uses PostgreSQL full-text ranking. Elasticsearch uses BM25.
  MariaDB uses the index only while it fits in `mhnsw_max_cache_size`; see [docs/ENV.md](docs/ENV.md#documents-in-mariadb).
  Qdrant uses deterministic hashed sparse lexical weights with inverse document frequency, **not BM25**. Scores are not comparable across engines;
  hybrid fusion combines ranks rather than adding raw scores. The Qdrant sparse hash can theoretically collide.
- All branches enforce scope before search results leave the adapter, with a second check in the pipeline.
  Document scope-derived IDs prevent cross-tenant replacement. Live SQL templates must explicitly apply the trusted
  scope parameters appropriate to their schema; a SQL regex is not an authorization system.
- Qdrant/Elasticsearch replacement is eventual, not an atomic multi-chunk transaction: new chunks are written first,
  then old ones removed. Concurrent same-document writes must be serialized by the caller. PostgreSQL/MariaDB/SQLite replacement
  is transactional. For strict version visibility, use per-version indexes plus an application-controlled alias swap.
- A namespace suffix fingerprints embedding configuration and metadata schema. Changing embedding space/revision starts
  a separate index; it does not migrate old data. Embeddings never fallback to a different model space.
- The request deadline prevents further work and constrains network/query timeouts. It cannot forcibly interrupt an
  already-running local GPU/native extraction call; strict wall-clock isolation needs worker processes.
- Raw retrieved text is untrusted. Pattern matching and LLM-based checks reduce some risks but are not perfect classifiers.
  Support is measured over claims the evaluator identified, so evaluator omissions/errors remain possible.
- No streaming before output validation, automatic cross-provider data-policy approval, automatic scheduler,
  distributed cache, or background workers. Retrieval/guardrail policies are trusted deployment configuration.
