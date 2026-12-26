# Current work

Status: `active`. 0.5.0 to 0.15.0 are merged (pull requests 2, 3, 4, 6, 7, 8, 10, 12, 13 and 14). The setting for answers that
reach their length limit (0.16.0, RAG-064) is on branch `claude/project-thread-jzggqh`, in a pull request of its own.

Checks: see "Release 0.16.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. No run with a real LLM or embedding model, and no evaluation set of real questions. This includes AI-written SQL,
   guardrail prompts, routes, plans, streaming, relevance grades and rerankers. The owner made this a future task on 2026-12-24; do not ask for a key.
2. Docling, the local vision model and splitting by tokens never run: they need Hugging Face. The owner accepted this on 2026-12-24.
3. The container image has not been built.
4. GitHub tests every change (`.github/workflows/configurable-rag.yml`), without a real model and without gap 2.
5. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.
6. `start.py` has not run from start to finish on Windows or macOS; the unit tests cover only how it finds its files.
7. Ragas 0.4.3 needs langchain-community 0.4.1; a newer Ragas may lift that.
8. Changing a list of people means adding the document again; there is no call that changes only the list.
9. A provider that does not say why an answer ended leaves a cut-off unnoticed.

Next action: the owner merges the pull request for 0.16.0.
