# Run the remaining integration tests

These tests use real services or model weights. Missing settings are skipped during ordinary `pytest` runs.
The explicit integration runner treats missing settings as failures, so an unconfigured service cannot appear to pass.
Only use disposable test databases: the database tests create uniquely named test indexes/tables and remove them afterwards.
They do not touch other indexes/tables. Hosted model tests send synthetic policy text and can consume API credits.

## Database tests

From the package root:

```bash
pip install '.[dev,llm,elasticsearch,qdrant,postgres,mysql,sql]'
podman compose -f integration/compose.yaml up -d postgres qdrant elasticsearch
```

Docker users can replace `podman compose` with `docker compose`. Podman needs a Compose provider installed.
The supplied Compose configuration has not been executed in the development environment. It binds ports to localhost,
uses public development credentials and starts no production services. Start only the databases you need.
Image tags select test versions; pin image digests in your own reproducible environment after pulling them.

Wait for the services to accept connections. Enable pgvector once in this disposable PostgreSQL instance:

```bash
podman compose -f integration/compose.yaml exec -T postgres psql -U ragtest -d ragtest -c 'CREATE EXTENSION IF NOT EXISTS vector'
export RAG_TEST_POSTGRES_URL='postgresql://ragtest:ragtest@127.0.0.1:15432/ragtest'
export RAG_TEST_QDRANT_URL='http://127.0.0.1:16333'
export RAG_TEST_ELASTICSEARCH_URL='http://127.0.0.1:19200'
python scripts/run_integration.py tracking pgvector qdrant elasticsearch
```

Tests cover keyword/vector/hybrid queries, typed/date filters, tenant isolation, parent expansion,
replacement/idempotency/deletion, and PostgreSQL live queries, read-only transactions, timeouts and database sync.
Database vector mechanics use deterministic test embeddings; real embedding models have their own separate test.

Optional MySQL/MariaDB:

```bash
podman compose -f integration/compose.yaml up -d mysql mariadb mariadb-search
export RAG_TEST_MYSQL_URL='mysql://ragtest:ragtest@127.0.0.1:13306/ragtest'
export RAG_TEST_MARIADB_URL='mysql://ragtest:ragtest@127.0.0.1:13307/ragtest'
export RAG_TEST_MARIADB_SEARCH_URL='mysql://ragtest:ragtest@127.0.0.1:13308/ragtest'
python scripts/run_integration.py mysql mariadb mariadb-search
```

These tests exercise scope binding, row limits, read-only session settings, query timeout, snapshot sync and AI-written SQL.
After tests, remove only this disposable stack:

```bash
podman compose -f integration/compose.yaml down -v
```

## Real hosted model

Install `.[dev,llm,structured]`. Set environment variables locally; do not put API keys in YAML or commit them.

```bash
export RAG_TEST_MODEL_CONFIG="$PWD/integration/model.yaml"
export RAG_TEST_LLM_MODEL='openai/your-served-model'
export RAG_TEST_LLM_URL='http://your-server:8200/v1'
# Set RAG_TEST_LLM_KEY in your environment; a keyless local endpoint may accept a dummy value.
python scripts/run_integration.py model
```

The test inserts a synthetic document with a known 17-day leave policy, requests an answer and checks its answer,
citations, confidence assessment and JSON schema. This is a connectivity/behavior smoke test, not an accuracy benchmark.
The test forces an isolated temporary SQLite corpus instead of using the search database in the supplied profile.
Enable the profile's semantic guards or provider schema enforcement to exercise those settings with your model.

For embeddings, edit `integration/embedding.yaml` to match the model's actual dimensions and set:
`RAG_TEST_EMBEDDING_CONFIG` (absolute profile path), `RAG_TEST_EMBEDDING_MODEL`,
`RAG_TEST_EMBEDDING_URL`, and `RAG_TEST_EMBEDDING_KEY`. Then run:

```bash
python scripts/run_integration.py embeddings
```

The test checks count, dimensions, finite values and distinct embeddings for different texts.

## PDF extraction and local models

Use a short PDF containing a known phrase. For OCR, use a scanned/image-only PDF so the test actually needs OCR.
Install `[documents]` for native Docling, `[ocr]` for OCR, `[vision]` for local VLM, or `[pdf,llm]` for remote vision.
First-use model weights may download and local VLM may need more memory than your machine provides.

Set `RAG_TEST_PDF_CONFIG` to the absolute path of `integration/pdf.yaml` and `RAG_TEST_PDF_EXPECT` to a phrase
that must appear in the extracted text. Set the matching input PDF path:

| Target | Input variable |
|---|---|
| `pdf-native` | `RAG_TEST_PDF_NATIVE` |
| `pdf-ocr` | `RAG_TEST_PDF_OCR` |
| `pdf-vlm` | `RAG_TEST_PDF_VLM` |
| `pdf-remote` | `RAG_TEST_PDF_REMOTE` |

Remote vision also needs `RAG_TEST_VISION_MODEL`, `RAG_TEST_VISION_URL` and `RAG_TEST_VISION_KEY`.

```bash
python scripts/run_integration.py pdf-native pdf-ocr
# Select other targets only after configuring their inputs and dependencies.
```

For actual local embeddings, reranking and tokenization install `[local-models]`, set model repository names or local
paths in `RAG_TEST_LOCAL_EMBEDDING`, `RAG_TEST_LOCAL_RERANKER`, `RAG_TEST_TOKENIZER`, and run:

```bash
python scripts/run_integration.py local-models
```

## LiteLLM Proxy guardrails

Deploy/configure your chosen gateway guardrail first. Set `RAG_TEST_PROXY_CONFIG` to your RAG YAML profile using
`guardrails.mode: litellm_proxy` and model guardrail names. Set `RAG_TEST_PROXY_BLOCK_TEXT` to a harmless test string
that your configured policy must reject. Then run:

```bash
python scripts/run_integration.py proxy
```

The test expects a policy rejection and verifies it did not cause fallback to another model. It does not deploy
external guardrail providers or determine the quality of their classifiers.

## Reports and remaining checks

The runner writes `integration-results.xml` (JUnit XML); use `--report another.xml` to change the path.
Run tests on a reachable endpoint with valid credentials. A failed or skipped test is not proof of working integration.
Redis-backed distributed routing, actual image build/run, concurrency/throughput and representative model-quality
benchmarks remain deployment checks; this small suite does not certify them.


## Context and reviewed real-data evaluation (0.4)

Hosted compression and session smoke (isolated synthetic document):

```bash
export RAG_TEST_CONTEXT_CONFIG="$PWD/integration/context.yaml"
# Set RAG_TEST_LLM_MODEL, RAG_TEST_LLM_URL and RAG_TEST_LLM_KEY locally.
python scripts/run_integration.py context
```

Your existing indexed corpus and reviewed JSONL evaluation data:

```bash
export RAG_TEST_EVAL_CONFIG=/absolute/path/to/your-rag.yaml
export RAG_TEST_EVAL_DATASET=/absolute/path/to/reviewed-cases.jsonl
export RAG_TEST_EVAL_SCOPE='{"tenant_id":"company-a","user_id":"reviewer"}'
python scripts/run_integration.py gold-evaluation
```

The profile must enable evaluation with nonempty `minimum_scores`. The test does not ingest, delete or
replace corpus documents. Model calls and explicitly enabled monitoring/feedback persistence do run.
No real dataset or credentials are supplied in this package. Missing environment settings cause an explicit
selected target to fail; ordinary unit-suite runs skip these two cases. The complete opt-in suite now has 16 cases.
