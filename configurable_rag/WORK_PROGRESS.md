# Current work

Status: `active`. Phases 1 (PostgreSQL tracking), 2 (settings from `.env`), 3 (LangGraph workflow), 4 (setup page and
ZIP) and 5 (MariaDB document search) were merged with pull request 2 as 0.5.0. Guardrails with own prompts
(0.6.0) and complete document ingestion (0.7.0: ways to send, read and split) are on branch
`claude/project-thread-hau574`, pull request 3, not merged. Optional ingestion with context files (0.8.0) is on
`claude/project-thread-w9mbsz`, a pull request on top of pull request 3. Next is phase 6: proof and release. Phases and open
decisions: https://claude.ai/artifact/Rc4GpFn4pT2CCEMbbD8q32

Checks on 2026-12-24, Python 3.12: see "Release 0.8.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. No run with a real LLM or embedding model, and no evaluation set of real questions. Guardrail prompts need the same check.
2. Docling, the local vision model and splitting by tokens never run: they need Hugging Face. The owner accepted this on 2026-12-24. AI extraction ran only with a stand-in model.
3. API has one shared key and one fixed scope, so the audit trail cannot tell its users apart.
4. No CI for this package; the container image has not been built.
5. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.
6. The download has no licence yet, and `start.py` has not run on Windows or macOS.
7. Ragas 0.4.3 needs langchain-community 0.4.1; a newer Ragas may lift that.

Next action: run with a real AI and embedding model, which needs a key from the owner; then test Windows and macOS.
