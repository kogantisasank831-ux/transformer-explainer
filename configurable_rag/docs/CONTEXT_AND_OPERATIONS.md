# Context and operations — version 0.4

All additions are optional. An absent section or `enabled: false` keeps the feature off.
No new dependency is added: model operations reuse LiteLLM, and state uses Python's SQLite module.
See `examples/context.yaml` for a complete profile. It enables several features and needs your models,
metadata, and approved SQL connection. Start with the sections you need; do not copy it expecting a no-model demo.

## Retrieved-text summarisation

`retrieved_text_summary` selects exact passages from each sufficiently large retrieved chunk. The model
returns passages; code verifies each is a contiguous substring, in source order, with no extra fields.
It rejects empty, invented, reordered, oversized or non-compressing results. Invalid compression withholds
the answer (`source_unavailable`). It does not silently fall back to an unbounded prompt.

- `model`: an existing alias in `models.yaml`.
- `trigger_chars`: minimum chunk length that triggers compression.
- `max_input_chars`: maximum input per chunk; larger inputs require narrower retrieval/chunking.
- `max_output_chars`: maximum selected text length per chunk.

Source IDs, document/page/version metadata and citations survive compression. Final `sources` contain the
selected text and an `original_ref`; `original_sources` contains the corresponding original guarded text,
using the same final source ID. Originals are returned separately and are **not** sent back into the answer
prompt. They are not persisted automatically. Within one request, identical compression is reused during
follow-up checks; no cross-request answer/evidence cache has been introduced.

The evidence checker sees the same compressed context as the answer model. Output guards and confidence
checks still run. Exact excerpts prevent invented summary text, but an excerpt can omit a qualification or
conflicting fact. Enable the evidence checker and evaluate on real questions before relying on compression.
The context bound includes serialized per-source metadata; document text can still be truncated and marked
when the final budget is smaller. It is a character bound, not a model-token or whole-prompt token guarantee.

## Tool-result summarisation

`tool_result_summary` has the same settings. The model selects sorted, unique row indices from an approved
SQL result. Code copies **complete original rows** rather than letting the model rewrite values. Dates,
identifiers, units and other columns present in those rows remain intact. No LLM arithmetic is performed.

The selected result preserves the tool name, fetch timestamp and original SQL truncation flag, and adds:
`selected_row_indices`, `original_row_count`, and `selection_incomplete`. Original row count refers only
to the bounded result returned by the tool, not every row in the database. The original guarded result is
available in `original_sources`. Missing rows do not imply that records are absent. Use approved SQL
aggregate queries for totals and counts. If even the compressed result plus provenance will not fit,
the request stops and requires a narrower query.

This compresses results used by `ask`. Direct `query_tool()` / `/tools/{name}` returns the original bounded
structured result. The request trace retains tool execution events, names, durations and truncation status;
there is no separate prose summary of the execution trace.

## Session history and rolling summary

Supply a `session_id` to `ask`, `/ask`, or `rag ask --session-id`. Without an ID, the request stays stateless.
Enable `sessions`, set `rewrite_model`, and declare trusted `scope_fields` such as tenant and user IDs.
Session IDs accept letters, digits, underscore and hyphen, up to 128 characters.

```python
scope = {"tenant_id": "company-a", "user_id": "user-17"}  # From trusted authentication.
first = rag.ask("What is our annual leave allowance?", scope=scope, session_id="chat-1")
second = rag.ask("Who approves it?", scope=scope, session_id="chat-1")
rag.delete_session("chat-1", scope=scope)
```

Sessions are scoped by the full trusted scope, session ID, metadata policy and configuration base directory.
Never pass unverified tenant/user values to the SDK. The bundled API uses its existing fixed deployment
`trusted_scope`: its shared API key represents one principal. Multi-user deployments need an authentication
adapter that supplies verified per-user scope, or separate credentials/deployments. A session ID is not
an authentication credential.

`recent_turns` keeps complete recent question/answer pairs. If `sessions.summarisation` is enabled, older
turns are folded into a bounded rolling model summary. If disabled, older turns are discarded with a trace
event. The summary stores user intent, supplied identifiers, preferences and unresolved questions; prior
assistant claims are labelled unverified. New questions are resolved against this context, then ordinary
retrieval/tool calls run again. History is never inserted as factual source evidence or used to change
trusted access scope. Tool results are not stored in session history.

`max_history_chars` bounds serialized history. Very long individual messages are truncated and labelled;
additional old turns may be removed to fit. A model summary that cannot fit fails closed. Summary creation,
question resolution, generation, checking and escalation share the same model-call/time budget. A failed
summary or exhausted budget withholds that turn's answer and leaves previous history intact.

State is persisted in `sessions.path` across restarts. `ttl_seconds` is an idle expiry refreshed by a
successful turn; expired records are removed during later session acquisition. SQLite leases prevent
simultaneous turns from overwriting each other, including across local processes using the same file.
A busy session returns HTTP 429. A stale writer cannot commit after its lease expires. The lease lasts
request deadline plus a short cleanup margin; process crashes recover after that expiry. Use a local
persistent disk, not an untested network filesystem. This is not a distributed memory service.

## Freshness and authority

Enable `freshness` and declare its fields in metadata. `timestamp_field` holds the document update/effective
version time as an ISO date/time. Date-only and naive timestamps are interpreted as UTC. Future timestamps,
records older than `max_age_days`, missing dates and unknown authorities are excluded; `missing: error`
turns missing/invalid metadata into a source error. Future/stale dates are always excluded.

Within each `document_key_field` group, prefer the first authority in `authority_order`, then the newest
timestamp. With no authority list, choose by timestamp alone; with no document key, group by document ID.
All chunks tied to the chosen authority/date remain eligible and preserve their relevance ranking.
This is applied after scoped candidate retrieval and before reranking/top-k selection.

**Selection covers retrieved candidates only.** It does not query the entire index to prove that no newer
version exists. Increase `candidate_count` appropriately and use document replacement/sync to remove old
versions. Metadata must accurately identify the policy/document and authority. It does not establish trust
in arbitrary sources or apply a business freshness guarantee to live SQL; expose the underlying business
update timestamp in SQL when needed.

## API concurrency and client reuse

`api.concurrency: {enabled: true, max_requests: 4}` creates a fixed worker pool during FastAPI lifespan.
Each worker owns and reuses its Rag instance, model routers, store clients, and SQL engines. A Rag instance
is never used concurrently by two API requests. Clients are closed after pending work ends on shutdown.
This avoids assuming that every backend or local model is thread-safe.

Requests exceeding capacity receive HTTP 429 and `Retry-After: 1`; there is no unbounded work queue.
Cancelling the HTTP waiter does not release a worker while its blocking operation is still running.
Limits are **per API process**: two workers at the server-process level double configured capacity and
client/model copies. Start small when using local models, which may be loaded once per worker. Cooperative
request deadlines and backend timeouts remain in effect; threads do not forcibly interrupt Python work.
Disabled concurrency preserves the previous per-request client lifecycle. Direct SDK Rag instances should
not be shared between simultaneous threads.

## Persistent monitoring

`monitoring` records `ask` requests, including failed/abstaining answer requests, to its configured SQLite
path. It stores status, elapsed time, model calls, provider-reported token usage, escalation count, empty or
failed retrieval count, tool calls/errors, and abstentions. It stores no question, answer or source text.
Token usage unavailable from a provider is not estimated. Separate direct `retrieve`/`query_tool` calls and
API admission rejections are not included in these answer metrics.

Use `rag.metrics(scope=...)`, `rag --config ... metrics --scope scope.json`, or authenticated `GET /metrics`.
Results include counts by status and mean/p95 answer latency. Scope must match the answer request scope;
there is no cross-tenant metrics endpoint. `retention_days` filters reads and prunes records on new writes.
Storage failures are logged without replacing an otherwise valid answer. Monitoring does not estimate money
cost or provide an external dashboard/exporter.

## Feedback and real-data evaluation

`feedback` is an independent opt-in. It stores the resolved question and request status so a reviewed
correction can become an evaluation case. This **does persist question text**, unlike monitoring.
It does not automatically persist full answers/evidence. Ask returns a `request_id` when monitoring or
feedback is enabled; submitting feedback requires feedback to have been enabled when that request ran.

```python
feedback_id = rag.submit_feedback(
    {
        "request_id": answer.request_id,
        "rating": "unhelpful",  # or helpful
        "comment": "The current policy changed.",
        "reference": "Employees receive 22 days annually.",
        "expected_sources": ["policy-2026.txt"],
    },
    scope=scope,
)
# A trusted reviewer checks the correction against authoritative evidence first.
rag.approve_feedback(feedback_id, scope=scope)
rag.export_feedback("reviewed-cases.jsonl", scope=scope)
```

Authenticated `POST /feedback` accepts the same fields. Review approval and export are trusted SDK/CLI
operations, not public API routes. A request has one editable feedback record; editing revokes approval.
Unknown, expired, or out-of-scope request IDs are rejected. Export contains only approved records with both
a reference answer and expected sources, and refuses to overwrite a file. Retention is measured from the
underlying request. Enable separate paths for sessions, monitoring and feedback.

CLI equivalents: `feedback feedback.json`, `approve-feedback ID`, `export-feedback reviewed.jsonl`, each
with `--scope scope.json` and the main `--config` option. Approval records a human decision; it does not
prove that the supplied reference is correct. Re-ingest changed policies before rerunning evaluation.

The evaluation harness now supports optional `expected_status` (for clarification/abstention examples),
per-case latency, `minimum_scores`, and `max_unanswered_rate`. A failed gate makes `rag evaluate` exit 1.
Missing metrics and empty datasets fail gates. Unanswered cases are not silently averaged into successful
answer scores; their fraction is reported separately. Expected abstentions still count toward the configured
unanswered-rate limit, so choose that limit to match your dataset. Exact-match is strict normalized text
matching; paraphrased correct answers may fail it. Prefer reviewed references plus faithfulness/context
metrics for open-ended answers.

Create a real gold dataset from reviewed feedback or manually curated JSONL. Include answerable questions,
missing/ambiguous IDs, stale policies, conflicting sources, no-evidence cases and multi-source questions.
The provided fixtures are synthetic and are not a substitute for your production evaluation set.
For direct verification against your own indexed corpus and actual model, see the `gold-evaluation` target
in `integration/README.md`. No private data or endpoint credentials are bundled.

## Validation and limits

See `VALIDATION.md` for executed tests. Live model quality, live server compatibility and production load
remain environment-specific validation steps. Compression may lose information; conversation rewriting
and summaries may make mistakes. Use original source evidence, configured checks, and reviewed test cases.
No cache, streaming, distributed job scheduler or automatic online learning is introduced.

API lifecycle references: https://fastapi.tiangolo.com/advanced/events/ and https://fastapi.tiangolo.com/async/.
SQLite connection reference: https://docs.python.org/3.13/library/sqlite3.html.
