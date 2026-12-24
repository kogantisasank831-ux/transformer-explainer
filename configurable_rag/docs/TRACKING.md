# PostgreSQL tracking

PostgreSQL is the one required database. Set its address in `RAG_POSTGRES_URL`. Nothing runs without it: a
request is recorded before any search or model call, so when PostgreSQL is down the API answers HTTP 503
instead of doing work that leaves no record.

## Settings

```yaml
tracking:                          # every line is optional; these are the defaults
  connection_env: RAG_POSTGRES_URL # name of the environment variable with the address
  namespace: rag                   # table prefix; use another one per application in a shared database
  retention_days: 365              # older records are deleted
  store_text: true                 # false: keep no questions, answers or tool parameters
  resume_hours: 1                  # how long a stopped question can continue; 0 switches it off
  timeout_seconds: 10
```

The database user must be allowed to create tables on first use. Tables are upgraded automatically; when several
servers start together, one upgrades and the others wait. A server older than its tables refuses to start.

## What is recorded

`rag_requests` has one row per request, for `ask`, `retrieve`, `tool`, `ingest`, `delete` and `sync`:

| Columns | Meaning |
|---|---|
| `scope`, `session_id`, `created_at`, `finished_at` | who asked, in which chat, and when |
| `question`, `resolved_question`, `answer` | text after redaction; the resolved question is the follow-up rewritten with its chat |
| `sources`, `model`, `detail`, `trace` | documents and model used, tool or document details, each step |
| `status` | `answered`, `ok`, another answer status, or the error type |
| `latency_seconds`, `prompt_tokens`, `completion_tokens`, `model_calls`, and counters | usage |

- A row starts as `started`. If it stays that way, the server stopped before finishing, or could not save the end.
- `attempts` is above 1 when the question was resumed, and `resume_until` is set while it still can be. See
  [WORKFLOW.md](WORKFLOW.md) for resuming and for the tables LangGraph adds.
- Token counts are the ones the model provider reports, for answers and embeddings. They are never estimated.
- A question refused by a rule or for its size is recorded without its text.
- Requests refused before they reach the package are not recorded: a wrong API key, invalid JSON, or HTTP 429.
- `scope` identifies the user only as well as your application does. The bundled API has one fixed scope for its key.

## Reading it

| Need | Python | Command | API |
|---|---|---|---|
| One chat | `rag.history("chat-1", scope=scope)` | `rag history chat-1 --scope scope.json` | `GET /sessions/chat-1` |
| Audit trail of one scope | `rag.audit(scope=scope)` | `rag audit --scope scope.json` | not offered |
| Audit trail of everyone | `rag.audit(all_scopes=True)` | `rag audit --all-scopes` | not offered |
| Totals | `rag.metrics(scope=scope)` | `rag metrics --scope scope.json` | `GET /metrics` |

Totals need `monitoring.enabled`, and chats need `sessions.enabled`. Recording does not depend on either. You can
also query the tables with SQL:

```sql
SELECT date(created_at) AS day, count(*), sum(prompt_tokens + completion_tokens) AS tokens
FROM rag_requests WHERE operation = 'ask' GROUP BY day ORDER BY day;
```

## Chats

`sessions.ttl_seconds` limits how long follow-up questions remember earlier turns. The history itself stays for
`retention_days`. Only one turn of a chat runs at a time, across all servers; another one gets HTTP 429.

Deleting a chat removes its questions, answers, saved steps and feedback. The audit rows stay without that text, so the
record still shows that the requests happened.

With `store_text: false`, follow-up memory still holds recent turns until `ttl_seconds` passes, because rewriting a
question needs them. Turn `sessions` off to store no text at all. `feedback` needs `store_text`.
