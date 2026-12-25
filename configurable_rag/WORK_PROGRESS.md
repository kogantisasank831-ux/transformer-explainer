# Current work

Status: `active`. 0.5.0 to 0.12.0 are merged (pull requests 2, 3, 4, 6, 7, 8 and 10). The LiteLLM upgrade (0.14.0) is on branch
`claude/project-thread-jzggqh`, in a pull request of its own. The chat page and streaming (0.13.0) are in pull request 12.

Checks: see "Release 0.14.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. No run with a real LLM or embedding model, and no evaluation set of real questions. This includes AI-written SQL,
   guardrail prompts, routes and plans. The owner made this a future task on 2026-12-24; do not ask for a key.
2. Docling, the local vision model and splitting by tokens never run: they need Hugging Face. The owner accepted this on 2026-12-24.
3. The container image has not been built.
4. GitHub tests every change (`.github/workflows/configurable-rag.yml`), without a real model and without gap 2.
5. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.
6. `start.py` has not run from start to finish on Windows or macOS; the unit tests cover only how it finds its files.
7. Ragas 0.4.3 needs langchain-community 0.4.1; a newer Ragas may lift that.
8. Changing a list of people means adding the document again; there is no call that changes only the list.
9. An answer that stops at the model's `max_tokens` is shown as if it were whole; nothing reads the finish reason.

Next action: the owner merges the pull requests for 0.13.0 and 0.14.0. Whichever is second needs the version number and
this file merged by hand, and a test in `tests/test_streaming.py` for an answer that the server ends early.
