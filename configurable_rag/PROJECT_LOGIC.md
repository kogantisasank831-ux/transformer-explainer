# Configurable RAG logic

Scope: the `configurable_rag/` package, imported from the owner's upload on 2026-12-23. Its package layout
predates `docs/SERVICE_LAYOUT.md` and was kept. The settings contract is [docs/CONFIGURATION.md](docs/CONFIGURATION.md);
behavior and limits are in [README.md](README.md). No gate has been accepted: this is a debugged import, not a
release candidate.

| ID | Behavior | Implementation | Verification |
|---|---|---|---|
| RAG-001 | Trusted scope filters every search and write; ranking statistics in SQLite use only visible chunks | implemented | unit tests; real PostgreSQL, Qdrant, Elasticsearch |
| RAG-002 | Keyword search matches any question word on every backend | implemented | `tests/integration/test_servers.py` on real servers |
| RAG-003 | Answers need valid source citations, otherwise they are withheld | implemented | `tests/test_pipeline.py`, `tests/test_fixes_0_4_1.py` |
| RAG-004 | Storage, SQL and model outages give a status, never a raw client exception | implemented | `tests/test_fixes_0_4_1.py` |
| RAG-005 | Live SQL is read-only, scoped, row-limited and time-limited | implemented | real PostgreSQL, MySQL, MariaDB |
| RAG-006 | Answer quality with a real model | implemented | not verified: only stand-in models were used |

Change impact: SQLite table layout changes need a migration in `adapters/sqlite.py`; metadata or embedding settings
change the index name and need re-ingestion.
