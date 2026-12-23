# Current work

Status: `blocked` on the owner's priorities. 0.4.1 fixes are complete; see [CHANGELOG.md](CHANGELOG.md).

Checks on 2026-12-23, Python 3.12: 197 local tests; 6 database integration tests against real PostgreSQL, Qdrant,
Elasticsearch, MySQL and MariaDB; command-line ingest and ask on three databases with a stand-in model server.

Open gaps, for planning:

1. No run with a real LLM or embedding model, and no evaluation set of real questions.
2. PDF through Docling, OCR and local vision models never run. A converter is rebuilt for each page when pages are
   routed individually.
3. API has one shared key and one fixed tenant; no per-user login, upload endpoint, streaming or web page.
4. No CI for this package; the container image has not been built.
5. Unchanged documents are embedded again on every re-ingestion.
6. No stemming ("expenses" does not match "expense") and no approximate vector index on PostgreSQL.
7. One suspicious chunk blocks the whole answer instead of being dropped.
8. The evaluation gate counts a correct "I don't know" as unanswered (`test_evaluation_gates_and_negative_cases`).

Next action: agree which gaps to build first, then write their requirements before coding.
