# Current work

Status: `active`. Phases 1 (PostgreSQL tracking), 2 (settings from `.env`), 3 (LangGraph workflow) and 4 (setup page and
ZIP) are complete on pull request 2 as 0.5.0. Next is phase 5: MariaDB document search. Phases and open decisions:
https://claude.ai/artifact/Rc4GpFn4pT2CCEMbbD8q32

Checks on 2026-12-24, Python 3.12: see "Release 0.5.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. No run with a real LLM or embedding model, and no evaluation set of real questions.
2. PDF through Docling, OCR and local vision models never run.
3. API has one shared key and one fixed scope, so the audit trail cannot tell its users apart.
4. No CI for this package; the container image has not been built.
5. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.
6. The download has no licence yet, and `start.py` has not run on Windows or macOS.
7. Ragas 0.4.3 needs langchain-community 0.4.1; a newer Ragas may lift that.

Next action: write the requirements for phase 5 in `PROJECT_LOGIC.md`, then build the adapter.
