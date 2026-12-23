# Changelog

## 0.4.1 (2026-12-23)

### Upgrade

Run `rag init` once per configuration. It upgrades existing Qdrant collections in place (word weighting and
payload indexes). SQLite indexes move to the new layout automatically on first use, which is one-way: 0.4.0
cannot read them afterwards. No re-ingestion is needed. If you set `retrieval.min_score` for PostgreSQL or
Qdrant keyword search, choose it again, because those raw scores changed.

### Fixed

- PostgreSQL keyword search required every word of the question to be in one chunk, so ordinary questions
  returned nothing. It now matches any word and ranks by how many match.
- Qdrant keyword search gave "how" and "the" the same weight as meaningful words. It now uses inverse document
  frequency.
- Documents above roughly 280 KB could not be ingested with embeddings: embedding batches used up the 8-call
  request limit. Batches no longer count against it, and ingestion has its own
  `limits.ingestion_deadline_seconds` (900). Other model calls during ingestion are still limited.
- Answers citing `[S1, S2]` were rejected as uncited.
- Non-English text was sent to models as `\uXXXX` escapes, and redaction/blocking patterns could not match it in
  live SQL results.
- A search database outage raised a raw client exception (HTTP 500). It now returns `source_unavailable`.
- Searching before `init` crashed. It now says to run init.
- Model, SQL and storage failures left no trace of their cause. The error type and status are now logged, without
  message text, which can contain prompts or credentials.
- `temperature: null` leaves the parameter out for reasoning models that reject `temperature: 0`.
- `#` comments inside Markdown code blocks were treated as headings.
- Token chunking added a final chunk that only repeated the previous overlap.
- Dates such as `20260928` were accepted but compared incorrectly in range filters.
- SQL templates could not contain an escaped colon, as in `'HH24\:MI'`.
- A non-ASCII API key returned HTTP 500 instead of 401.
- Large Elasticsearch documents were sent as one bulk request that could exceed the server limit.
- `constraints-tested.txt` could not be installed (`fsspec` conflicted with `datasets`).
- The MySQL timeout integration test used `SLEEP`, which MySQL ends without an error.

### Faster and cheaper

- SQLite search keeps an inverted index and separate vectors instead of parsing every chunk on each query.
  Rankings and scores are identical. Ingestion does more work per chunk in exchange.
- Prompts leave out hashes, scores and empty fields. API and SDK results still contain them.
- LLM guard checks run once per text and only on the chunks that will be used, unless a scoring model reads all
  candidates.

### Measured

| | 0.4.0 | 0.4.1 |
|---|---|---|
| SQLite keyword search, 5,000 chunks | 615 ms | 4 ms |
| SQLite vector search, 5,000 chunks x 384 dimensions | 571 ms | 41 ms |
| SQLite ingestion, 5,000 chunks | 2.7 s | 7.3 s |
| Prompt for five very short chunks | 2,232 characters | 482 characters |
| Prompt for a 510-character Hindi chunk | 3,153 characters | 639 characters |

Keyword search quality: 71 documents (this repository's skills), each queried with its own description as a
question. This is a small comparison between versions, not a benchmark for your data.

| Backend | Right document first | Right document in top 5 |
|---|---|---|
| PostgreSQL | 0 → 40 | 0 → 57 |
| Qdrant | 21 → 44 | 38 → 61 |
| Elasticsearch | 51 → 51 | 63 → 63 |
| SQLite | 50 → 50 | 65 → 65 |
