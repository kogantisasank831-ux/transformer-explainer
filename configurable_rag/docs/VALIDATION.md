# Validation report

Updated on 2026-09-29 using Python 3.12.14, Linux.

## Executed

**177 tests passed; 16 live-integration cases skipped because their endpoint/model settings were absent.**
Ruff checks and formatting passed. Skipped tests are not counted as passed.

- No optional integration imports on package import; all absent features stay off.
- Strict/duplicate-key YAML parsing, dependency validation, invalid settings and disabled operations.
- Real SQLite ingestion, persistence, BM25 retrieval, metadata filters, tenant separation, replacement/deletion.
- Failed extraction preserves the previous document; re-ingestion does not duplicate chunks.
- Real Qdrant embedded-client keyword/vector/hybrid retrieval, date filters, scope and update/delete.
- Elasticsearch filter construction and PostgreSQL bound-parameter filter compilation.
- Real LiteLLM Router/OpenAI-compatible HTTP dispatch against a local test server: 429 fallback, exact retry count,
  no hidden retries when disabled, 401 rejection without fallback, shared attempt budget.
- Scripted-model tests for grounded answers, citation checks, evaluator parsing, low support/completeness escalation,
  re-evaluation, missing evidence, guardrail block, retrieval recovery and budget exhaustion.
- Live SQL templates executed against SQLite with read-only access, scope binding and row-limit/truncation checks.
- FastAPI authentication, disabled-route absence, trusted scope and request-schema validation.
- Semantic chunk grouping with deterministic embeddings and embedding-model index separation.
- All four configured LiteLLM routing strategies dispatch through real Router against a local HTTP server.
- Provider JSON-schema response format is transmitted; local schema checks reject invalid output and trigger configured escalation.
- Native PDF text extraction and PDFium PNG rendering executed on a two-page generated PDF; only the unreadable page
  was routed to a scripted remote vision response, with the custom extraction prompt and original page numbers preserved.
- Retrieval raw/linear/sigmoid/LLM/custom scoring, weighted/custom/rubric/citation answer scoring, nonfinite rejection.
- Semantic injection/content checks across stages, segmentation, output blocking and pre-scoring injection rejection;
  local classifier token-window behavior tested with a deterministic fake, not downloaded model weights.
- Parent expansion with actual SQLite/Qdrant clients, ordering, bounds, scope rejection and repeated-heading separation.
- JSONL manifests, metadata prevalidation, continue-on-error reports and disabled operations.
- Snapshot and incremental ingestion from a real SQLite source: scoped deletion, tied-watermark replay, tombstones,
  checkpoint retention after failure and rejection of truncated results before writes.
- Built-in dataset scoring and actual Ragas 0.4.3 metric code driven by a scripted gateway.
- Every supplied runnable YAML profile validates without network access.
- Python wheel and source distribution built; packaged CLI smoke-tested with the local example.

Tests intentionally use synthetic documents and local model responses. They do not establish real-model answer quality,
retrieval recall on a business corpus, safety-classifier effectiveness, concurrency capacity or deployment throughput.

## Not executed here

| Integration | Validation still required |
|---|---|
| Elasticsearch | Start an Elasticsearch 8.x server, initialize mapping, ingest and query real data |
| PostgreSQL/pgvector | Install `vector` extension, exercise actual transactions and vector/full-text queries |
| MySQL/MariaDB | Exercise read-only grants, server-specific timeout settings and live queries |
| Qdrant server | Validate server payload indexes and deployment performance; embedded client was tested |
| Docling native/OCR/VLM | API inspected from pinned 2.130.0 distribution; model weights/conversion not executed |
| Local embedding/reranking/tokenizer models | Download approved models and validate outputs/dimensions/performance |
| Remote vision / semantic classifiers | Verify real transcription and blocking quality with your chosen endpoints/models |
| LiteLLM real providers | Set real endpoints/keys, verify model capabilities, rate limits and data policies |
| LiteLLM Proxy guardrails | Deploy the gateway and required guardrail integrations; verify actual blocking |
| Container runtime | Build/run Containerfile on your Podman/Docker host |

The test run reported non-failing warnings for embedded Qdrant payload indexes and Ragas legacy metric APIs.
Ragas is pinned to 0.4.3 with a tested LangChain compatibility set; its future API migration is not implied by this release.
No warning was treated as proof of server functionality. Redis-backed distributed routing was not exercised.

## Suggested deployment acceptance checks

1. Run the local quickstart and tests first.
2. Use a separate test namespace for your chosen external database.
3. Verify two tenant scopes cannot retrieve or replace each other's documents.
4. Test a tiny known document and known SQL result against your real model endpoints.
5. Simulate primary endpoint failure; check attempt counts in the returned trace.
6. Use labelled questions with expected evidence to tune thresholds; verify unknown questions abstain.
7. Measure latency, memory and concurrency on your own data before selecting production limits.

The full executed Python dependency snapshot is `constraints-tested.txt`. It is not a compatibility guarantee
for unexecuted ML extras. Docling is pinned separately; local model stacks need their own hardware-tested lockfile.

## Release checks

The combined tested extras resolved successfully with pip. Wheel and source distribution contain the new modules;
the installed-wheel CLI runs the batch ingestion/evaluation quickstart. The shipped examples and schema are current.
Ragas adds optional LangChain dependencies; the default builtin evaluator does not import or require them.

## Integration-test follow-up (2026-09-28)

The 91-test local suite was rerun successfully. A separate opt-in suite now contains 14 cases for real
Elasticsearch, Qdrant, pgvector, PostgreSQL/MySQL/MariaDB live SQL, hosted generation, remote embeddings,
LiteLLM Proxy rejection, four PDF extraction modes, and local embedding/reranking/tokenizer models.
All 14 were skipped in this environment because their explicit service/model settings were absent.
The strict integration runner fails if a selected target is unconfigured; it cannot turn missing settings into a pass.

Execution blockers observed here:

- No Docker/Podman executable, GPU, database endpoint settings, or model API credentials were available.
- Direct access attempts to Elastic artifacts, GitHub releases and Hugging Face timed out.
- A standalone PostgreSQL distribution downloaded through pip, but the environment cannot switch from its root
  process to the non-root user PostgreSQL requires. No PostgreSQL instance was started and no system users were created.

The service Compose file and new live-integration test bodies remain unexecuted against live services.
Do not treat their presence as completed deployment validation. Follow `integration/README.md` to execute them on
an appropriately configured server. These tests create only uniquely named disposable fixtures, then remove them.
Container builds, Redis-distributed routing, load tests and representative model-quality evaluation remain pending.

The short feature inventory is `docs/FEATURE_LIST.md`.

## Intelligent retrieval release (0.3.0)

The complete suite now passes 134 tests (91 existing + 43 decision-workflow tests), with the same 14
unconfigured live-integration cases skipped. No additional external service was claimed as verified.

New tests cover structured question planning, pre-search clarification, exact requirement/source validation,
missing-evidence recovery, unchanged tenant/user filters in follow-up searches, conflict abstention,
planner omissions, repeated-query suppression, round limits, shared model-call budgets, output guardrails,
prevalidation of every SQL argument before execution, real SQLite live queries, explicit tool-call precedence,
independent disabled features, FastAPI behavior, and existing answer-confidence escalation after evidence passes.

The intelligent example validates without contacting models. Schema, wheel and source distribution are updated.
An installed-wheel scripted-model smoke check verifies the new workflow is packaged and callable. Real planner and
checker quality needs evaluation against representative questions with your chosen hosted models. This release
adds no conversation memory, source-priority engine, arbitrary calculations, or autonomous follow-up SQL execution.


## Context and operations release (0.4.0)

Adds 43 local tests covering exact-passage and complete-row compression, invalid model output, shared
model budgets, request-local compression reuse, original evidence retention, checker integration,
persistent sessions, user isolation, scope validation, TTL expiry, busy/stale session leases, rolling
summary failures/rollback, history limits, worker reuse/parallelism/cancellation/shutdown, authenticated
API routes, persisted usage metrics, feedback scoping/retention/review/export, freshness selection,
serialized evidence bounds and evaluation gates. No new dependency was added.

Two additional optional integration cases cover hosted-model compression/multi-turn summaries and an
operator-provided reviewed dataset against a real model/corpus. These are prepared, not executed here.
The original 14 service/model integration cases also remain unexecuted without configuration.
No production-scale load test or live summarisation-quality claim is made.

The historical 0.3 limitations above describe that release; 0.4 adds session memory and candidate-level
source-priority rules as described in CONTEXT_AND_OPERATIONS.md.

Installed-package smoke: built the 0.4.0 wheel/sdist, installed the wheel into an isolated target, and
confirmed imports came from that wheel. A scripted gateway exercised retrieved-text compression, two
persistent conversation turns, a rolling summary, six shared model calls, stored usage/count metrics,
and reviewed feedback export. This checks packaging and local orchestration, not live-model quality.


## Documentation and requirements review 29 September 2026

The full suite was rerun unchanged: 177 passed, 16 skipped, 7 non-failing warnings.
Added 15 complete scenario profiles and companion scope/filter/parameter/metadata/evaluation files.
All profiles validate through the actual loader, their referenced SQL/schema files exist, and the
no-model profile successfully initializes, ingests the sample policy and retrieves annual-leave text.
Runtime source matches the previously delivered 0.4.0 package. The scenario README and workflow/code
guide record implementation boundaries and external validation requirements, with the requirement
matrix in IMPLEMENTATION_AUDIT.md.

## Release 0.4.1, 23 December 2026

197 local tests pass. The database integration tests ran for the first time against real servers, and all pass:
PostgreSQL 17 with pgvector (search and live SQL), Qdrant 1.19.0, Elasticsearch 8.19.3, MySQL 8.4 and MariaDB 11.4.
Scenarios 03, 04 and 05 were run from the command line on those databases, with a stand-in HTTP model server for
embeddings and answers. A wheel installed with only the core dependencies ran the README quickstart. This replaces
the "not executed" entries above for those databases. The 10 model, PDF, proxy and evaluation-data cases are still
not executed.

## Release 0.5.0, 24 December 2026

314 local tests pass; they use SQLite in place of PostgreSQL. 28 integration tests pass on real servers: 11 for tracking
and resuming and 3 for search and live SQL on PostgreSQL 17 with pgvector, 10 for document search on MariaDB 11.8.10
(two of them check that MariaDB 11.4 and MySQL 8.4 are refused), and one each on Qdrant 1.19.0, Elasticsearch 8.19.3,
MySQL 8.4 and MariaDB 11.4. The 10 cases that need a real model were skipped.

MariaDB with 30,000 made-up passages of 384 dimensions found on average 98% of the 20 nearest passages through its
index, and all of them under a filter. With the default 16 MB of index memory the index alone found about 75% on a
similar set of 20,000, without an error; the package then compares every passage, which found all of them in about
0.4 seconds.

Resuming was tested by stopping a question at each of its 8 model calls. Every time the resumed question repeated only
the interrupted call. With real API processes, the first was killed while the model was writing; the second refused the
question for 35 seconds, then finished it with one model call. Afterwards 150 questions from 8 parallel clients were
answered, and no saved steps were left behind. Saving the steps added about 22 ms to a question's median time.

The setup page and the package were compared on 400 random combinations: every file the page called complete loaded, and
every other one was refused. In Chromium every switch was clicked, and a file was downloaded and loaded again unchanged.
Starting from the ZIP, with a file made on the page, `start.py` took 25 seconds to a working setup with PostgreSQL in
Docker, and the example question was answered with a stand-in model. The same was done with Qdrant and with MariaDB. With Elasticsearch,
MariaDB, chat and the API, every connection check and an API search passed. This ran on Linux only.

With only a `.env` file, a query file and a stand-in model server, `rag check`, `init`, `ingest` and `ask` worked with
documents in PostgreSQL, Elasticsearch, Qdrant and SQLite, each answering from a document and from MariaDB. Switching
MariaDB off left the document answers working. The API started from `.env` and kept a chat.

Two API processes with a stand-in model shared one chat through PostgreSQL. After the first was killed, the second
continued the chat and answered 200 questions from 8 parallel clients. While PostgreSQL was stopped the API returned
HTTP 503, and it recovered without a restart.

## Release 0.6.0, 24 December 2026

348 local tests and the 11 PostgreSQL tracking tests pass. With a file from the setup page, PostgreSQL 17 and a stand-in judge, `rag ask` and the API refused
an off-topic question, a hidden instruction and an answer that broke an own rule, each with the chosen message. An email
address was hidden in the answer. A question with four AI rules used three judge calls. How well a real model
follows the prompts was not tested. The database servers were not tested again, because search did not change.

## Release 0.7.0, 24 December 2026

406 local tests pass, with real PDF, Word, PowerPoint, Excel, CSV, HTML, PNG and JPG files made by the tests. The
setup page and the package agree on 400 random combinations. From the ZIP, with a file from the setup page and PostgreSQL
17, the API took a PDF by path, a Word file by base64, an Excel file and a picture by upload and a text by link, and
found each in the search. A PDF with a scanned page used pdfplumber for the text and RapidOCR for the scan. Tesseract
read the picture. A path outside the folder and a server that is not listed were refused.

A PDF with 150 full pages took 0.4 seconds with PDFium, 1 second with pypdf and 18 seconds with pdfplumber, including
the search database. AI extraction ran with a stand-in model, not a real one. Docling, the local vision model and
splitting by tokens download files from Hugging Face, which was not reachable, so they were not run. The other search
databases were not tested again.

## Release 0.8.0, 24 December 2026

420 local tests and the 11 PostgreSQL tracking tests (PostgreSQL 16) pass. The setup page and the package agree on 400
random combinations, now with and without document search. From the ZIP, with files made by the setup page in Chromium:

- Files only: a Word file was refused before `rag convert`, then converted and used in an answer.
- SQL only: a query on a PostgreSQL business database was picked and used in an answer.

Neither installation had a search database or a search table. Both used a stand-in model, so how well a real model
reads the files was not tested. Other search databases, OCR, Docling, the local vision model and splitting by tokens
were not run; the owner accepted the last three as untested.

## Release 0.16.0, 26 December 2026

687 unit tests pass on Linux with Python 3.12 and 3.13, and one was skipped because Tesseract is not installed. Ragas passed in
an installation of its own.

With the real LiteLLM and a local server, answers that ended with the finish reason `length` were withheld, shown with a
note or left alone as set, with and without streaming. No real AI provider was used. The database tests were not run
again; no code for a database changed.

## Release 0.15.0, 25 December 2026

669 unit tests pass on Linux without the Ragas test and those that need a server. The tests for searching and answering again
use scripted replies in place of the AI, and numbers in place of a reranker: they show when a new try starts, what it is
given and when it stops. They do not show how well a real model rewords a search or grades a passage, nor that 0.5 is a
good lowest score. No real cross-encoder was run. The setup page and the package agree on 400 random combinations
with the new settings, and the new choices were clicked in Chromium.

## Release 0.14.0, 25 December 2026

637 unit tests pass on Linux with Python 3.12 and LiteLLM 1.114.2, and one was skipped because Tesseract is not
installed. Ragas passed in an installation of its own.

A local server ended a streamed answer without a finish reason, in the formats of OpenAI, Anthropic and Gemini. LiteLLM
1.102.1 returned the first part as a whole answer; 1.114.2 raised an error for each. The part already shown is taken back, and the backup model answers if there is one. No
real AI provider was used.

Not covered: an answer that stops at the model's own `max_tokens`, or a whole (not streamed) answer without a finish
reason. The package does not report either.

## Release 0.13.0, 25 December 2026

635 unit tests pass on Linux, one of them (Ragas) in an installation of its own. The tracking tests pass on PostgreSQL 16.
Tests that need another search or SQL server were not run again; the code for them did not change.

From the ZIP, with PostgreSQL 16 and a small HTTP server standing in for the AI, in Chromium: `rag chat` did not start without
a person while documents had lists of people. As `alice` it answered word by word, named the source, understood a
follow-up question and never used the document that only `bob` may see. An answer without a source appeared and was taken
back. HTML in an answer was shown as text. Without the key in the address the page could not ask.

Streaming with a real AI provider was not tested, nor were other browsers.

## Tests on GitHub, since 25 December 2026

`.github/workflows/configurable-rag.yml` runs when the package changes: the unit tests on Linux (Python 3.12 and 3.13)
and Windows, the Ragas test in an installation of its own, and the database tests on PostgreSQL 17 with pgvector,
Elasticsearch 8.19.3, Qdrant 1.19.0, MySQL 8.4, MariaDB 11.4 and MariaDB 11.8. The page of each run has its result.

The unit tests also run on macOS, but only on main or when started by hand, because GitHub often has no free Mac. They had not
run there when this was written. Intel Macs cannot install the tested versions: onnxruntime and cryptography have no files for them.

The live and AI-written SQL tests passed on MySQL 8.4 and MariaDB 11.4 there for the first time.
Real models, Docling, the local vision model and splitting by tokens are not part of it.

## Release 0.12.0, 25 December 2026

611 unit tests pass on Linux, one of them (Ragas) in an installation of its own. The tracking tests pass on PostgreSQL 16.
Tests that need another search or SQL server were not run again; the code for them did not change.

From the ZIP, with a small HTTP server standing in for the AI: "What warranty applies to the product in RFQ-7?" first read the
product X200 from PostgreSQL and then searched the documents for "X200 warranty". The answer had both results.
How well a real model links lookups was not tested.

## Release 0.11.0, 25 December 2026

596 unit tests pass on Linux, one of them (Ragas) in an installation of its own. The tracking and AI-written SQL tests pass on
PostgreSQL 16. The search and access tests on PostgreSQL with pgvector, Elasticsearch, Qdrant and MariaDB were not run again;
the code for these databases did not change. The page and the package agree on 400 random combinations.

From the ZIP, with a small HTTP server standing in for three AI models: "What is the status of RFQ-7?" ran only SQL on
PostgreSQL, "What is a PO?" used no source, a policy question searched only the documents, and a comparison went through
the planner and used both. Each step called the model chosen for it. A question sent to general knowledge by mistake was
handed back and answered from the sources.

How often a real model picks the right route was not tested, and neither was the quality of its plans.

## Release 0.10.0, 25 December 2026

565 unit tests pass on Linux, one of them (Ragas) in an installation of its own, and one was skipped. The tracking, search
and access tests pass on PostgreSQL 17 with pgvector, Elasticsearch 8.19.3, Qdrant 1.19.0 and MariaDB 11.8. Two cases that
check the refusal of a MySQL and a MariaDB 11.4 server were not run, nor were the live SQL tests on MySQL and MariaDB.

On each search database, five documents with up to 1,000 names were searched by words, by meaning and both, as people with
similar names: other capitals, parts of a name, accents, quotes and wildcards. Each found only their own documents.

A scanned page with the stamp "CONFIDENTIAL RFQ-2026-118 Scanned 24 December 2026 Page 3 of 20" (14 tokens) was saved
as only that stamp under the old limit. With 25 tokens, RapidOCR read the whole page, and a title page with three words
kept its own text. The value 25 is a judgement, not a measurement on a large collection of documents.

## Release 0.9.0, 24 December 2026

553 tests pass on Linux, among them the tracking, search, live SQL and AI-written SQL tests on PostgreSQL 16 with pgvector
and the live and AI-written SQL tests on MariaDB 10.11. Ragas passed in an installation of its own. One case needs MariaDB
11.4 to check a message and could not pass on 10.11; 29 cases without their server or model were skipped. The setup page and
the package agree on 400 random combinations with the new files.

Statements that change data, read other tables, columns or people's rows, call functions with side effects or hide a
second statement were refused before they reached the database, each for the intended reason. The same tests check that
ordinary joins, groups, subqueries, `WITH`, windows and dates return the right rows.

From the ZIP, with settings made on the page in Chromium: `start.py` put the files in place and all checks passed. A
stand-in model first asked for a column that is not listed, was refused, corrected its query, and the answer hid an email
address with guardrails on the answer only. How good the SQL of a real model is was not tested. AI-written SQL has not
run on a MySQL server, and MariaDB 11.8 document search was not run again.

