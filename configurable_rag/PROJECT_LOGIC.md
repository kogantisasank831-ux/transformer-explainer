# Configurable RAG logic

Scope: the `configurable_rag/` package, imported from the owner's upload on 2026-12-23. Its package layout
predates the [service layout](https://github.com/kogantisasank831-ux/engineering-skills/blob/main/docs/SERVICE_LAYOUT.md) and was kept. The settings contract is [docs/CONFIGURATION.md](docs/CONFIGURATION.md);
behavior and limits are in [README.md](README.md). This is not a release candidate.

The owner approved building the plug-and-play plan on 2026-12-24, starting with phase 1, PostgreSQL tracking
(RAG-007 to RAG-012) and continuing with phase 2, settings from `.env` (RAG-013 to RAG-015), and phase 3, the
LangGraph workflow (RAG-016 to RAG-020), phase 4, the setup page and download (RAG-021 to RAG-024), phase 5, MariaDB document search (RAG-025 to RAG-027), guardrails (RAG-028 to RAG-030) and document ingestion (RAG-031 to RAG-033) and optional ingestion (RAG-034 to RAG-036) and SQL modes, config files and guardrail stages (RAG-037 to RAG-043), all asked for on the same day. Access lists and the token limit for OCR (RAG-044 to RAG-048) were asked for on 2026-12-25, as were question routes and the planner's own model (RAG-049 to RAG-053) and step-by-step lookup (RAG-054 to RAG-055), and the chat page and streaming answers (RAG-056 to RAG-059), and both retries (RAG-060 to RAG-063). Cut-off answers (RAG-064) were asked for on 2026-12-26. `G1` to `G3` pass for those phases only. Plan:
https://claude.ai/artifact/Rc4GpFn4pT2CCEMbbD8q32

| ID | Behavior | Implementation | Verification |
|---|---|---|---|
| RAG-001 | Trusted scope filters every search and write; ranking statistics in SQLite use only visible chunks | implemented | unit tests; real PostgreSQL, Qdrant, Elasticsearch |
| RAG-002 | Keyword search matches any question word on every backend | implemented | `tests/integration/test_servers.py` on real servers |
| RAG-003 | Answers need valid source citations, otherwise they are withheld | implemented | `tests/test_pipeline.py`, `tests/test_fixes_0_4_1.py` |
| RAG-004 | Storage, SQL and model outages give a status, never a raw client exception | implemented | `tests/test_fixes_0_4_1.py` |
| RAG-005 | Live SQL is read-only, scoped, row-limited and time-limited | implemented | real PostgreSQL, MySQL, MariaDB |
| RAG-007 | PostgreSQL is the only required database; without it no request starts (owner, 2026-12-24) | implemented | `tests/integration/test_tracking.py`; server stopped and restarted |
| RAG-008 | Every operation has one audit row, written before the work and completed after it, including failures | implemented | `tests/integration/test_tracking.py` |
| RAG-009 | A chat can continue on another server; one turn at a time | implemented | two API processes on PostgreSQL 17, one killed |
| RAG-010 | Deleting a chat removes its text and feedback and keeps the audit row (proposed, not confirmed by the owner) | implemented | `tests/integration/test_tracking.py` |
| RAG-011 | Tables are versioned; released entries in `MIGRATIONS` are never edited | implemented | concurrent upgrade test |
| RAG-012 | Text is stored for 365 days by default; both are settings (proposed, not confirmed by the owner) | implemented | unit and retention tests |
| RAG-013 | Every optional part can be switched on and off by a setting; only PostgreSQL is always on (owner, 2026-12-24) | implemented | `tests/test_settings.py`, one case per switch |
| RAG-014 | Set variables win over `.env`, which wins over `config/*.yaml`, which wins over `rag.yaml`; mistakes name the setting and never show values | implemented | `tests/test_settings.py` |
| RAG-015 | `SETTINGS` in `settings.py` is the only list of settings, with the file of each; the setup page and the files in `config` must be built from it | implemented | completeness and template tests |
| RAG-016 | Every answer runs as a LangGraph workflow whose state is in PostgreSQL (owner, 2026-12-24) | implemented | all answer and access tests run through it |
| RAG-017 | A stopped or failed question resumes after its last finished step, on any server; finished model calls are not repeated | implemented | `tests/test_workflow.py`, one case per model call; `tests/integration/test_tracking.py`; API process killed and resumed on another |
| RAG-018 | Resuming needs the same scope, settings and version, and only one attempt runs at a time | implemented | `tests/test_workflow.py`; six concurrent attempts on PostgreSQL |
| RAG-019 | Saved steps are deleted with the finished question or its chat, otherwise after 1 hour (proposed, not confirmed by the owner) | implemented | `tests/test_workflow.py` |
| RAG-020 | With `store_text: false` no step is saved | implemented | `tests/test_workflow.py` |
| RAG-021 | An HTML page lets the user choose the parts and creates `.env` and `config` (owner, 2026-12-24) | implemented | `tests/test_setup_page.py`; every switch clicked in Chromium |
| RAG-022 | The page and the package agree: a file the page calls complete loads, and one it rejects does not | implemented | 400 random combinations in `tests/test_setup_page.py` |
| RAG-023 | Nothing typed on the page is sent anywhere | implemented | content security policy; no request seen in Chromium |
| RAG-024 | The package is a ZIP that anyone can download, use and edit (owner, 2026-12-24) | implemented | from ZIP to answer on Linux with a stand-in model; Windows and macOS not verified |
| RAG-025 | Documents can be stored and searched in MariaDB 11.8 or later; optional like every other part except PostgreSQL (owner, 2026-12-24) | implemented | `tests/integration/test_servers.py`, `tests/integration/test_mariadb_search.py` on MariaDB 11.8.10 |
| RAG-026 | Trusted scope is compared byte for byte in MariaDB, so `a`, `A` and `a ` are different tenants | implemented | `tests/integration/test_mariadb_search.py` |
| RAG-027 | The MariaDB vector index is not used when it does not fit in the server's memory limit, because it then misses results | implemented | `tests/integration/test_mariadb_search.py`; measured on 30,000 passages |
| RAG-028 | The user chooses each guardrail separately and writes its prompt (owner, 2026-12-24) | implemented | `tests/test_guardrails.py`, `tests/test_setup_page.py`; prompts not verified with a real model |
| RAG-029 | A guardrail decision that cannot be read refuses the text | implemented | `tests/test_guardrails.py` |
| RAG-030 | In a chat, topic and own rules judge the completed question; hidden instructions and unsafe content are checked before any other model sees it | implemented | `tests/test_guardrails.py` |
| RAG-031 | The person who sets up or calls the package chooses how documents are split and read (owner, 2026-12-24) | implemented | `tests/test_ingestion.py`, `tests/test_setup_page.py`; Docling, vlm and token not run, accepted by the owner on 2026-12-24 |
| RAG-032 | Every call names how it sends the file: path, base64, url, text or upload (owner, 2026-12-24) | implemented | `tests/test_ingestion.py` |
| RAG-033 | A call can use a method that costs money or a large installation only if the settings allow it; paths stay in one folder and downloads on listed servers | implemented | `tests/test_ingestion.py` |
| RAG-034 | Ingestion and document search run only when switched on; a project can use SQL alone (owner, 2026-12-24) | implemented | `tests/test_settings.py`, `tests/test_context_files.py` |
| RAG-035 | A few files can be turned into Markdown and used directly, without ingestion (owner, 2026-12-24) | implemented | `tests/test_context_files.py`; answer quality not verified with a real model |
| RAG-036 | Context files are used whole or not at all: too much text or an unconverted file stops the question. The limit of 60,000 characters is proposed, not confirmed by the owner | implemented | `tests/test_context_files.py` |
| RAG-037 | SQL comes from approved queries only, from the AI only, or from approved queries with AI-written SQL as addition; chosen in config (owner, 2026-12-24). `approved` is the default (proposed) | implemented | `tests/test_written_sql.py`; quality of the SQL not verified with a real model |
| RAG-038 | AI-written SQL is parsed, checked against an allow-list and written again; the text from the model never runs. Only listed tables and columns, one read-only `SELECT`, row and time limits | implemented | `tests/test_written_sql.py`; `tests/integration/test_written_sql.py` on PostgreSQL 16 and MariaDB 10.11, not on MySQL |
| RAG-039 | A table with `scope` shows only rows of the trusted scope, also in joins and subqueries; without a trusted value nothing runs | implemented | same tests |
| RAG-040 | Only secrets are in `.env`; everything else is in separate files in `config` (owner, 2026-12-24). A secret in `config` is an error | implemented | `tests/test_settings.py` |
| RAG-041 | Guardrails run on the question, after retrieval, on the answer, or not at all, as the user chooses (owner, 2026-12-24); a rule that would never run is an error | implemented | `tests/test_guardrails.py` |
| RAG-042 | The licence is MIT (owner, 2026-12-24) | implemented | `LICENSE`, package metadata |
| RAG-043 | No separate logins: the package is reused by many projects (owner, 2026-12-24) | implemented | nothing to build |
| RAG-044 | Access lists are optional. When on, each document names its people at ingestion, and the access check comes before the vector or keyword search (owner, 2026-12-25) | implemented | `tests/test_access.py`; `tests/integration/test_access.py` on PostgreSQL, Elasticsearch, Qdrant, MariaDB |
| RAG-045 | A question that names a record, such as an RFQ, which the person may not see is refused before any search or model call; a missing record gives the same message (design proposed by Claude) | implemented | `tests/test_access.py` |
| RAG-046 | Without a list a document is refused; `*` is everyone; without a person a question is refused (proposed) | implemented | `tests/test_access.py` |
| RAG-047 | The calling application is trusted to name the person: `scope` in Python, `X-RAG-User` in the API (proposed; follows RAG-043) | implemented | `tests/test_access.py` |
| RAG-048 | The user sets the fewest tokens on a PDF page before OCR (owner, 2026-12-25); the recommended default is 25 (proposed) | implemented | `tests/test_ingestion.py` |
| RAG-049 | Question routing is optional: each question goes down one route, such as SQL only, documents, or the model's own knowledge; users define their own routes (owner, 2026-12-25; the four default routes and the file `routes.yaml` are proposed) | implemented | `tests/test_question_routing.py`; choices of a real model not verified |
| RAG-050 | The planner is optional and has its own model (owner, 2026-12-25); with routing on it runs only for routes with `plan` (proposed) | implemented | `tests/test_question_routing.py` |
| RAG-051 | No route skips the access check or the guardrails; planning and later searches stay inside the route | implemented | `tests/test_question_routing.py` |
| RAG-052 | An answer from the model's own knowledge is marked by `basis` and a note, and cannot name sources; the model can hand the question back to the sources (proposed) | implemented | `tests/test_question_routing.py` |
| RAG-053 | A question that fits no route, or an unusable choice, may use every source (proposed) | implemented | `tests/test_question_routing.py` |
| RAG-054 | Optional, off by default: the planner reads the result of one lookup before it plans the next, up to a limit set by the user (owner, 2026-12-25; the default of 3 steps is proposed) | implemented | `tests/test_planner_steps.py`; plans of a real model not verified |
| RAG-055 | Every step has the same access checks, guardrails and route as the first; a lookup for a record the person may not see is left out | implemented | `tests/test_planner_steps.py` |
| RAG-056 | Optional, off by default: a chat page shows an answer, its sources and the route it took (owner, 2026-12-25) | implemented | `tests/test_streaming.py`; Chromium only |
| RAG-057 | The chat page is for trying out: only the same computer, a new key at every start, and the person is named in the terminal, never on the page (proposed; follows RAG-043 and RAG-047) | implemented | `tests/test_streaming.py` |
| RAG-058 | Optional, off by default: an answer appears word by word (owner, 2026-12-25), in Python, the API and the chat page, with the steps before it (proposed) | implemented | `tests/test_streaming.py`; not verified with a real provider |
| RAG-059 | Words that a check of the finished answer could hide or refuse are held back. The user may choose not to wait for the source check only; a refused answer is then taken back (proposed) | implemented | `tests/test_streaming.py` |
| RAG-060 | Optional, off by default: when no search result reaches the threshold, search again up to three times (owner, 2026-12-25), each time in other words; one try is the default (proposed by Claude, agreed by the owner) | implemented | `tests/test_retries.py`; rewrites of a real model not verified |
| RAG-061 | The user chooses who judges the results: reranker, AI, similarity or keyword score, and the threshold (owner, 2026-12-25). The keyword score works only with keyword search | implemented | `tests/test_retries.py`; no real reranker was run |
| RAG-062 | Optional, off by default: check that the answer fits the question, and write it again up to three times (owner, 2026-12-25), from the same evidence (proposed) | implemented | `tests/test_retries.py`; not verified with a real model |
| RAG-063 | After the last try nothing is guessed: no answer is written, or it is withheld | implemented | `tests/test_retries.py` |
| RAG-064 | The user chooses what happens to an answer that stops at `max_tokens`: withhold it, show it with a warning, or nothing (owner, 2026-12-26). The warning is the default, and `enforce` first writes a shorter answer when writing again is on (proposed) | implemented | `tests/test_cut_off.py`; not verified with a real provider |
| RAG-006 | Answer quality with a real model | implemented | not verified: only stand-in models were used |

Change impact: a new check of the finished answer needs an entry in `waits_for` in `streaming.py`, or streaming shows what it would refuse; workflow steps or state fields need a new `__version__`, so that older saved requests are refused; tracking table changes need a new entry in `MIGRATIONS` in `tracking.py`; SQLite search table layout changes need a migration in `adapters/sqlite.py`; a new SQL construct for the AI needs an entry in the allow-list of `written_sql.py` and a hostile test; metadata or embedding settings
change the index name and need re-ingestion.
