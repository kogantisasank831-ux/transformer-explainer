# Current work

Status: `active`. 0.5.0 to 0.12.0 are merged (pull requests 2, 3, 4, 6, 7, 8 and 10). The chat page and streaming answers (0.13.0,
RAG-056 to RAG-059) are on branch `claude/project-thread-2yp4ou`, in a pull request of their own.

Checks: see "Release 0.13.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. No run with a real LLM or embedding model, and no evaluation set of real questions. This includes AI-written SQL,
   guardrail prompts, routes, plans and streaming. The owner made this a future task on 2026-12-24; do not ask for a key.
2. Docling, the local vision model and splitting by tokens never run: they need Hugging Face. The owner accepted this on 2026-12-24.
3. AI-written SQL has not run on a MySQL server.
4. No CI for this package (offered, not answered); the container image has not been built.
5. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.
6. `start.py` has not run on Windows or macOS.
7. Ragas 0.4.3 needs langchain-community 0.4.1; a newer Ragas may lift that.
8. Changing a list of people means adding the document again; there is no call that changes only the list.

Next action: the owner merges the pull request for 0.13.0.
