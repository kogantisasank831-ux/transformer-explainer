# Configurable RAG logic

Scope: the `configurable_rag/` package, imported from the owner's upload on 2026-12-23. Its package layout
predates `docs/SERVICE_LAYOUT.md` and was kept. The settings contract is [docs/CONFIGURATION.md](docs/CONFIGURATION.md);
behavior and limits are in [README.md](README.md). This is not a release candidate.

The owner approved building the plug-and-play plan on 2026-12-24, starting with phase 1, PostgreSQL tracking
(RAG-007 to RAG-012) and continuing with phase 2, settings from `.env` (RAG-013 to RAG-015), and phase 3, the
LangGraph workflow (RAG-016 to RAG-020), phase 4, the setup page and download (RAG-021 to RAG-024), phase 5, MariaDB document search (RAG-025 to RAG-027), guardrails (RAG-028 to RAG-030) and document ingestion (RAG-031 to RAG-033) and optional ingestion (RAG-034 to RAG-036), all asked for on the same day. `G1` to `G3` pass for those phases only. Plan:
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
| RAG-013 | Every optional part can be switched on and off from `.env` alone; only PostgreSQL is always on (owner, 2026-12-24) | implemented | `tests/test_settings.py`, one case per switch |
| RAG-014 | Set variables win over `.env`, which wins over `rag.yaml`; mistakes name the setting and never show values | implemented | `tests/test_settings.py` |
| RAG-015 | `SETTINGS` in `settings.py` is the only list of `.env` settings; the setup page must be built from it | implemented | completeness and template tests |
| RAG-016 | Every answer runs as a LangGraph workflow whose state is in PostgreSQL (owner, 2026-12-24) | implemented | all answer and access tests run through it |
| RAG-017 | A stopped or failed question resumes after its last finished step, on any server; finished model calls are not repeated | implemented | `tests/test_workflow.py`, one case per model call; `tests/integration/test_tracking.py`; API process killed and resumed on another |
| RAG-018 | Resuming needs the same scope, settings and version, and only one attempt runs at a time | implemented | `tests/test_workflow.py`; six concurrent attempts on PostgreSQL |
| RAG-019 | Saved steps are deleted with the finished question or its chat, otherwise after 1 hour (proposed, not confirmed by the owner) | implemented | `tests/test_workflow.py` |
| RAG-020 | With `store_text: false` no step is saved | implemented | `tests/test_workflow.py` |
| RAG-021 | An HTML page lets the user choose the parts and creates `.env` (owner, 2026-12-24) | implemented | `tests/test_setup_page.py`; every switch clicked in Chromium |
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
| RAG-006 | Answer quality with a real model | implemented | not verified: only stand-in models were used |

Change impact: workflow steps or state fields need a new `__version__`, so that older saved requests are refused; tracking table changes need a new entry in `MIGRATIONS` in `tracking.py`; SQLite search table layout changes need a migration in `adapters/sqlite.py`; metadata or embedding settings
change the index name and need re-ingestion.
