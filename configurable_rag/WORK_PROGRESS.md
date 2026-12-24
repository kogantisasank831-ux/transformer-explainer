# Current work

Status: `active`. Phases 1 (PostgreSQL tracking) and 2 (settings from `.env`) are complete on pull request 2 as 0.5.0.
Next is phase 3: the LangGraph workflow. Phases and open decisions:
https://claude.ai/artifact/Rc4GpFn4pT2CCEMbbD8q32

Checks on 2026-12-24, Python 3.12: see "Release 0.5.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. The `[evaluation]` extra pins an older langchain-core than LangGraph 1.3 needs; phase 3 must resolve it.
2. No run with a real LLM or embedding model, and no evaluation set of real questions.
3. PDF through Docling, OCR and local vision models never run.
4. API has one shared key and one fixed scope, so the audit trail cannot tell its users apart.
5. No CI for this package; the container image has not been built.
6. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.

Next action: write the requirements for phase 3 in `PROJECT_LOGIC.md`, then build it.
