# Current work

Status: `active`. 0.5.0 to 0.8.0 are merged (pull requests 2, 3 and 4). SQL modes, settings in `config`, guardrail
moments and the MIT licence (0.9.0, RAG-037 to RAG-043) are on branch `claude/project-thread-llc89d`, in pull request 6, not
merged. Access lists and the token limit for OCR (0.10.0, RAG-044 to RAG-048) are on `claude/project-thread-c4rbwf`, which
builds on that branch, in pull request 7, not merged. Question routes and the planner's own model (0.11.0, RAG-049 to RAG-053)
are on `claude/project-thread-voz277`, which builds on 0.10.0, in a pull request of its own.

Checks: see "Release 0.11.0" in [docs/VALIDATION.md](docs/VALIDATION.md).

Known gaps:

1. No run with a real LLM or embedding model, and no evaluation set of real questions. This includes AI-written SQL,
   guardrail prompts, routes and plans. The owner made this a future task on 2026-12-24; do not ask for a key.
2. Docling, the local vision model and splitting by tokens never run: they need Hugging Face. The owner accepted this on 2026-12-24.
3. AI-written SQL has not run on a MySQL server.
4. No CI for this package (offered, not answered); the container image has not been built.
5. `docs/RAG_Workflow_Code_and_Audit.docx` still describes 0.4 and local SQLite state.
6. `start.py` has not run on Windows or macOS.
7. Ragas 0.4.3 needs langchain-community 0.4.1; a newer Ragas may lift that.
8. Changing a list of people means adding the document again; there is no call that changes only the list.
9. The planner decides all steps at once; a step cannot use the result of an earlier one.

Next action: the owner merges pull requests 6 and 7, then the one for 0.11.0.
