# Changelog

## 0.16.0 (2026-12-26)

An answer that reaches its length limit, and so stops in the middle, is no longer shown as if it were whole.

### Upgrade

- Such answers now end with a note. Set `cut_off_answers: ignore` in `config/model.yaml` to keep the old behaviour.
- Questions stopped under an earlier version cannot be resumed after the upgrade; ask them again.

### Added

- `RAG_CUT_OFF_ANSWERS`: `warn` shows the answer with a note (default), `enforce` withholds it with the status `cut_off`, and
  `ignore` does nothing. With `enforce` and `RAG_ESCALATION_ENABLED`, a shorter answer is written first.
- `cut_off` in the result, for applications that show their own message.

### Fixed

- When the model reaches the limit before it writes any text, as reasoning models can, the trace says so.

## 0.15.0 (2026-12-25)

Weak results are searched again, and answers that miss the question are written again. See [docs/RETRIES.md](docs/RETRIES.md).

### Upgrade

- Questions stopped under an earlier version cannot be resumed after the upgrade; ask them again.
- If you use `retrieval_scoring` with `method: llm_relevance`, check your threshold: the AI now grades up to 20 passages in
  one call, with another prompt.

### Added

- `RAG_RELEVANCE_METHOD`: who judges the results of a search: a reranker, the AI, similarity in meaning, or the keyword score.
- `RAG_RELEVANCE_MIN_SCORE`: results below this score are left out.
- `RAG_QUERY_REWRITE_ATTEMPTS`: search again up to 3 times. The default is 1.
- `RAG_ANSWER_CHECK_METHOD`: `relevance` checks only that the answer fits the question, also for answers from the model's own knowledge.
- `RAG_ESCALATION_ATTEMPTS`: write an answer again up to 3 times. The default is 1.

### Changed

- `RAG_RELEVANCE_SCORING_ENABLED` needs an AI model only when the AI judges.
- `RAG_ESCALATION_ENABLED` no longer needs a second model; without one, the AI model writes the answer again. It now sees the
  rejected answer.

### Fixed

- AI scoring took one model call for each candidate, 20 by default, so that one more search went over `RAG_MAX_MODEL_CALLS`.
- A second rewrite did not know the first one and could repeat the same search. A repeated search now ends the tries.
- Good results of an earlier try were lost when `min_hits` asked for more.
- Unreadable scores from the AI raised an internal error instead of the status `source_unavailable`.

## 0.14.0 (2026-12-25)

A newer LiteLLM, which notices a streamed answer that the AI server ends too early.

### Upgrade

- Install the package again: it now needs LiteLLM 1.114.2 or newer. The tested versions also move the OpenAI client from
  2.54 to 3.3. Settings stay the same.

### Fixed

- LiteLLM 1.102.1 passed on the first part of a streamed answer as if it were whole when the server ended it without an
  error. LiteLLM 1.114.2 reports an error. This matters only with streaming (0.13.0).

## 0.13.0 (2026-12-25)

A chat page to try the package, and answers that appear while they are made. See [docs/STREAMING.md](docs/STREAMING.md).

### Upgrade

- Questions stopped under 0.12.0 cannot be resumed after the upgrade; ask them again.

### Added

- `RAG_CHAT_PAGE_ENABLED`: `rag chat` opens a chat page with the answer, its sources, the route and the steps. Only the
  computer that runs it can open it, and the page cannot choose who asks. Off by default.
- `RAG_STREAMING_ENABLED`: `POST /ask/stream`, `on_event` in Python and the chat page show each step, and the words
  while the model writes them. Words that a check of the finished answer could still hide or refuse are held back. Off by default.
- `RAG_STREAMING_BEFORE_SOURCE_CHECK`: do not hold the words back for the check that the answer names its sources, which
  is on by default. A refused answer is taken back.
- `rag check` says which checks hold the words back.

## 0.12.0 (2026-12-25)

Questions where one lookup needs the result of another.

### Upgrade

- Questions stopped under 0.11.0 cannot be resumed after the upgrade; ask them again.

### Added

- `RAG_PLANNING_STEPS_ENABLED`: the planner reads what a step found before it plans the next one, such as the product in an
  RFQ and then the warranty of that product. Off by default. See [docs/ROUTING.md](docs/ROUTING.md).
- `RAG_PLANNING_MAX_STEPS`: the most steps for one question, 3 by default.

## 0.11.0 (2026-12-25)

Each kind of question can go its own way, and the planner has a model of its own.

### Upgrade

- Questions stopped under 0.10.0 cannot be resumed after the upgrade; ask them again.
- With planning on, the parts of the plan now also go to the model that writes the answer.

### Added

- `RAG_QUESTION_ROUTING_ENABLED`: a router sends each question to SQL, to the documents, to what the AI model knows, or to a
  route of your own in `config/routes.yaml`. See [docs/ROUTING.md](docs/ROUTING.md).
- `RAG_ROUTER_MODEL` and `RAG_PLANNING_MODEL`: another model for the router and for the planner.
- `route` and `basis` in every answer. `basis` tells an answer from your sources from one that the model knew by itself.
- `rag route` and `Rag.try_route` show which route a question takes.

## 0.10.0 (2026-12-25)

Documents that only some people may see, and your own limit for sending a PDF page to OCR.

### Upgrade

- With the page check on in `config`, the limit is now 25 tokens instead of 40 characters, so more scans with a stamp go to
  OCR. Set `pdf_page_min_tokens: 10` for about the old behaviour. Projects with only a `rag.yaml` keep their limits.
- If the second method fails on a page with too little text, the file is refused. It used to be saved with only that text.
- Your own search database class needs the new method `exists(filters)` when access is on.
- Questions stopped under 0.9.0 cannot be resumed after the upgrade; ask them again.

### Added

- `RAG_ACCESS_ENABLED`: every document lists who may see it, and every question names who is asking. A question about a
  record that the person may not see, such as an RFQ, is refused before any search or AI call. See
  [docs/ACCESS.md](docs/ACCESS.md).
- The header `X-RAG-User` for the HTTP API and `--user` for the command line.
- Document fields of type `list`.
- `RAG_PDF_PAGE_MIN_TOKENS`: the fewest tokens on a PDF page, 25 by default.

### Changed

- A short PDF page keeps the better of its readings instead of the last one.

## 0.9.0 (2026-12-24)

Choose who writes the SQL and when guardrails run. Settings move to the folder `config`; only passwords and keys stay in
`.env`. The package now has the MIT licence.

### Upgrade

- An old `.env` with all settings still works. `rag config` writes the same settings as files in `config`; `rag env` prints
  the secrets that belong in `.env`. Settings in `.env` win over the files, so remove them there afterwards.
- `rag env` no longer prints settings that are not secret.
- `queries.yaml` in the main folder is still found when `config/queries.yaml` does not exist.
- Questions stopped under 0.8.0 cannot be resumed after the upgrade; ask them again.

### Added

- `RAG_SQL_MODE`: `approved` runs only your queries, as before. `ai` lets the AI write the SQL, `both` does this only when
  none of your queries fits. The AI sees only the tables and columns you list; see [docs/SQL.md](docs/SQL.md).
- `rag tables` prints the tables of your databases to start that list, and `rag sql` shows what the AI writes for a question.
- Queries can be written directly in `queries.yaml` with `sql`, instead of in a file of their own.
- `RAG_GUARDRAIL_STAGES`: guardrails on the question, after retrieval, on the answer, or any combination. Personal data,
  hidden instructions, unsafe content and patterns can each have fewer moments than that.
- `config/*.yaml`, one file for each part, also as a ConfigMap. A part `advanced` in a file reaches every native setting.
- `api_base` can be written in the configuration instead of a variable.

### Changed

- The setup page downloads `rag-settings.zip` with `.env` and `config`. `start.py` puts them in place and keeps replaced
  files in `config.old`.

## 0.8.0 (2026-12-24)

Ingestion runs only when you need it. A project can answer from SQL alone, or from a few files turned into Markdown;
see [docs/SOURCES.md](docs/SOURCES.md).

### Upgrade

If you wrote `.env` by hand, add `RAG_SEARCH_ENABLED=true` to keep searching documents. Files from the setup page have
that line already. Projects with a `rag.yaml` are not affected.

### Added

- Context files: `RAG_CONTEXT_FILES_ENABLED` gives the AI a folder of files whole with every question, without search
  database, splitting or ingestion. They can be combined with SQL and document search.
- `rag convert` and `rag.convert_files()` turn PDF, Office, HTML, CSV and picture files into Markdown that you can correct.

### Changed

- Document search and ingestion are off until you switch on `RAG_SEARCH_ENABLED`. They used to be on.
- With no source at all, the package stops and names the three choices.
- The setup page asks for the sources first: business data, a few files, or document search.
- `RAG_PDF_PAGE_CHECK_ENABLED` no longer needs ingestion, because converting files uses it too.
- Questions stopped under 0.7.0 cannot be resumed after the upgrade; ask them again.

## 0.7.0 (2026-12-24)

Choose how files are read, how they are split and how they are sent, for the whole package or for one document; see
[docs/INGESTION.md](docs/INGESTION.md).

### Added

- Splitting by equal length, sentence, paragraph, page, own mark or not at all, besides the four earlier methods.
- PDFs with pypdf, pdfplumber (keeps tables) or PDFium; scans with RapidOCR or Tesseract; pages and pictures with an AI
  model and your own prompt. `docx`, `pptx`, `xlsx`, `html` and `csv` with small libraries.
- `rag.ingest_document()` and `POST /documents` take a path, base64, a link or text, and each call names which.
  `POST /documents/upload` takes a form upload, `DELETE /documents/{id}` deletes. All are off by default.
- `splitting` and `extraction` for one call, in Python, the API, `rag ingest` and manifests.

### Changed

- PDFs, pictures and Office files no longer need Docling, which stays available as a method. Passages of these files
  can differ from before; add the files again to get them.
- `RAG_PDF_MODE` still works: `native` means `docling`, `remote` means `llm`. Use `RAG_PDF_METHOD`. In `rag.yaml`,
  `pdf_mode` and `extractor` are now `pdf_method` and `office_method`; the error message says so.
- The splitting method `structure` is now called `heading`. The old name still works.
- The install extra `pdf` is now `files`. New: `tesseract`. `ocr` no longer installs Docling.
- With `RAG_PDF_PAGE_CHECK_ENABLED`, an empty page no longer refuses the whole file.
- A model that reads pages gets one call for each page on top of `RAG_MAX_MODEL_CALLS`. Longer scans used to fail.
- A damaged or unreadable file gives status 422 instead of 503. Request errors no longer repeat what was sent.

### Fixed

- A page whose extraction failed could be left out of the document without an error.
- PDFs that are encrypted only to restrict printing were refused.

## 0.6.0 (2026-12-24)

Guardrails can be chosen one by one, with prompts of your own; see [docs/GUARDRAILS.md](docs/GUARDRAILS.md).

### Added

- Refuse questions about other topics, hide personal data without AI, and up to three rules of your own on the setup
  page. `rag.yaml` takes any number.
- `prompt` and `applies_to` for every AI guardrail, and a message of your choice for refused questions.
- `rag guard` and `rag.try_guardrails()` show what the rules do with a text.

### Changed

- Guardrails that share a model share one call per text. Before, each cost one call for every document.
- With no `policies`, the content check now looks for hate, threats, sexual content, self-harm and crime. It was only
  told to look for "unsafe".
- The audit trail names the rule that refused a question.
- Questions stopped under 0.5.0 cannot be resumed after the upgrade; ask them again.

## 0.5.0 (2026-12-24)

Answers now run as a LangGraph workflow, and a stopped question can be resumed; see
[docs/WORKFLOW.md](docs/WORKFLOW.md). Every part can now be switched on or off in a `.env` file; see [docs/ENV.md](docs/ENV.md). PostgreSQL is now
required. It keeps the chat history, token counts, response times, feedback and a full audit trail.
See [docs/TRACKING.md](docs/TRACKING.md).

### Upgrade

1. Set `RAG_POSTGRES_URL`. The tables are created on first use.
2. Delete `path` and `retention_days` from `sessions`, `monitoring` and `feedback`, and `state_path` from
   `db_ingestion`. The error message names any that are left. Retention is now `tracking.retention_days`.
3. With pgvector storage, run `rag init` once to add the new indexes. Writes to the table wait while they are built.

Data in the old local SQLite files is not copied. Export reviewed feedback with 0.4.1 first if you need it. The first
database import starts from the beginning, and cannot know which rows were deleted since the last one.

### Added

- MariaDB 11.8 or later as a document database, for keyword, vector and hybrid search; see
  [docs/ENV.md](docs/ENV.md#documents-in-mariadb).
- Setup page `setup.html`: choose the parts in a browser and download the `.env` file. It works offline and has no
  network access. `rag setup` creates it from the package's own list of settings.
- `start.py` installs what `.env` needs, starts the chosen databases with Docker, tests every connection and creates the
  tables. `START_HERE.md` is the guide, and `scripts/build_download.py` builds the ZIP.
- `rag extras` prints the pip extras that the settings need.
- LangGraph workflow with its state in PostgreSQL. `rag.resume()`, `rag resume` and `POST /requests/{id}/resume`
  continue a stopped or failed question after its last finished step, on any server.
- `request_id` for `ask`, chosen by the caller, so that a question can be resumed after a crash.
- `tracking.resume_hours` and `RAG_RESUME_HOURS`.
- `.env` is loaded automatically and is enough by itself. Without `rag.yaml`, documents are stored in PostgreSQL.
- `rag env` prints every setting, `rag check` tests every connection, and `Rag.from_folder()` uses a folder.
- A `jobs` section in the tools file, for database imports.
- `tracking` section, always on. One row per question, search, live query, ingestion, deletion and import, written
  before the work starts, so failures and crashes are recorded too.
- `rag audit`, `rag history`, `Rag.audit()`, `Rag.history()` and `GET /sessions/{id}`.
- Chats, leases and database imports are shared safely between servers. A chat no longer depends on the folder the
  package runs from.
- `tracking.store_text: false` keeps questions, answers and tool parameters out of the record.
- HNSW vector index and an index on the tenant fields for pgvector.

### Changed

- Settings that cannot work together are refused earlier: AI answers without anything to search, png and jpg without
  OCR, and database import without a job.
- A `.env` file next to an existing `rag.yaml` is now read, and its values win. Unknown `RAG_` names in it are errors.
- `--config` also accepts a folder. The container starts with the folder `/config`.
- Self-hosted models no longer need a made-up key.
- PostgreSQL keyword search works without the pgvector client or extension.
- Every answer has a `request_id`. `monitoring` only switches the usage totals; recording does not depend on it.
- `delete_session` also removes the chat's text and feedback from the record.
- SQLAlchemy, psycopg, LangGraph and its PostgreSQL store are core dependencies.
- The `evaluation` extra uses the current langchain-core, so it can be installed next to LangGraph. It pins
  langchain-community 0.4.1, because Ragas 0.4.3 cannot be imported with 0.4.2.
- `source_unavailable` answers always have the same message. A live query planned twice runs once.
- `options` in a PostgreSQL address, for example to choose a schema, are no longer ignored.
- `rag init` works without document storage, to prepare the tracking tables.

### Measured

pgvector, 100,000 generated chunks with 384 dimensions, top 20, PostgreSQL 17 in a small container:

| Search | Exact | With index | Right results found |
|---|---|---|---|
| Tenant with 70,000 chunks | 34 ms | 5 ms | 99% |
| Tenant with 2,000 chunks, index only | 4 ms | 20 ms | 87% |

The index is slower and misses results for small tenants, so up to 10,000 permitted rows are compared exactly.
Recording a request takes about 3 ms on a local PostgreSQL.

## 0.4.1 (2026-12-23)

### Upgrade

Run `rag init` once per configuration. It upgrades existing Qdrant collections in place (word weighting and
payload indexes). SQLite indexes move to the new layout automatically on first use, which is one-way: 0.4.0
cannot read them afterwards. No re-ingestion is needed. If you set `retrieval.min_score` for PostgreSQL or
Qdrant keyword search, choose it again, because those raw scores changed.

### Fixed

- PostgreSQL keyword search required every word of the question to be in one chunk, so ordinary questions
  returned nothing. It now matches any word and ranks by how many match.
- Qdrant keyword search gave "how" and "the" the same weight as meaningful words. It now uses inverse document
  frequency.
- Documents above roughly 280 KB could not be ingested with embeddings: embedding batches used up the 8-call
  request limit. Batches no longer count against it, and ingestion has its own
  `limits.ingestion_deadline_seconds` (900). Other model calls during ingestion are still limited.
- Answers citing `[S1, S2]` were rejected as uncited.
- Non-English text was sent to models as `\uXXXX` escapes, and redaction/blocking patterns could not match it in
  live SQL results.
- A search database outage raised a raw client exception (HTTP 500). It now returns `source_unavailable`.
- Searching before `init` crashed. It now says to run init.
- Model, SQL and storage failures left no trace of their cause. The error type and status are now logged, without
  message text, which can contain prompts or credentials.
- `temperature: null` leaves the parameter out for reasoning models that reject `temperature: 0`.
- `#` comments inside Markdown code blocks were treated as headings.
- Token chunking added a final chunk that only repeated the previous overlap.
- Dates such as `20260928` were accepted but compared incorrectly in range filters.
- SQL templates could not contain an escaped colon, as in `'HH24\:MI'`.
- A non-ASCII API key returned HTTP 500 instead of 401.
- Large Elasticsearch documents were sent as one bulk request that could exceed the server limit.
- `constraints-tested.txt` could not be installed (`fsspec` conflicted with `datasets`).
- The MySQL timeout integration test used `SLEEP`, which MySQL ends without an error.

### Faster and cheaper

- SQLite search keeps an inverted index and separate vectors instead of parsing every chunk on each query.
  Rankings and scores are identical. Ingestion does more work per chunk in exchange.
- Prompts leave out hashes, scores and empty fields. API and SDK results still contain them.
- LLM guard checks run once per text and only on the chunks that will be used, unless a scoring model reads all
  candidates.

### Measured

| | 0.4.0 | 0.4.1 |
|---|---|---|
| SQLite keyword search, 5,000 chunks | 615 ms | 4 ms |
| SQLite vector search, 5,000 chunks x 384 dimensions | 571 ms | 41 ms |
| SQLite ingestion, 5,000 chunks | 2.7 s | 7.3 s |
| Prompt for five very short chunks | 2,232 characters | 482 characters |
| Prompt for a 510-character Hindi chunk | 3,153 characters | 639 characters |

Keyword search quality: 71 documents (this repository's skills), each queried with its own description as a
question. This is a small comparison between versions, not a benchmark for your data.

| Backend | Right document first | Right document in top 5 |
|---|---|---|
| PostgreSQL | 0 → 40 | 0 → 57 |
| Qdrant | 21 → 44 | 38 → 61 |
| Elasticsearch | 51 → 51 | 63 → 63 |
| SQLite | 50 → 50 | 65 → 65 |
