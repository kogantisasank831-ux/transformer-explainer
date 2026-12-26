# Answer workflow and resuming

A question runs as a [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) graph. After each step the
state is saved in PostgreSQL. If the server stops, or a model or database is down, the question continues after its
last finished step. Model calls that were already paid for are not repeated.

```mermaid
graph TD;
	__start__ --> understand;
	check -.-> __end__;
	check -.-> write;
	compose -.-> fetch;
	compose -.-> gather;
	compose -.-> next_step;
	compose -.-> search;
	fetch -.-> gather;
	fetch -.-> next_step;
	fetch -.-> search;
	gather -.-> __end__;
	gather -.-> review;
	next_step -.-> compose;
	next_step -.-> fetch;
	next_step -.-> gather;
	next_step -.-> search;
	plan -.-> __end__;
	plan -.-> compose;
	plan -.-> fetch;
	plan -.-> gather;
	plan -.-> next_step;
	plan -.-> search;
	review -.-> __end__;
	review -.-> search;
	review -.-> write;
	route -.-> __end__;
	route -.-> compose;
	route -.-> fetch;
	route -.-> gather;
	route -.-> plan;
	route -.-> search;
	route -.-> write;
	search -.-> gather;
	search -.-> next_step;
	understand --> route;
	write -.-> check;
	write -.-> plan;
```

| Step | What it does | Runs when |
|---|---|---|
| `understand` | Checks the question; in a chat, rewrites a follow-up so that it stands alone | always |
| `route` | Picks one of your routes, and its queries; see [ROUTING.md](ROUTING.md) | `question_routing` is on |
| `plan` | Chooses document searches and approved live queries | no route was picked, or it has `plan`; uses a model only with `planning` or `auto_route` |
| `compose` | Writes SQL for the listed tables, checks it, and corrects it once if refused | `sql_mode` is `ai` or `both` and SQL is needed |
| `fetch` | Runs the live queries | live data is needed |
| `search` | Searches the documents, always with the scope filter; can [search again](RETRIES.md) in other words | documents are needed |
| `next_step` | Reads the results so far and plans the next lookups, or none | step-by-step planning is on and the planner made the plan |
| `gather` | Reads the context files, fits the evidence into the context, and compresses it if that is on | evidence is needed |
| `review` | Checks that the evidence covers the question; can search again | `evidence_check` is on |
| `write` | Writes the answer | there is evidence, or the route uses what the model knows |
| `check` | Checks citations, format and quality; can send the answer back, up to three times | always |

Everything is in `src/configurable_rag/workflow.py`: one function per step, and `build()` for the order. To add a step,
write a function that takes `run` and `state` and returns the changed fields, then connect it in `build()`. State must
be plain JSON. Change `__version__` when steps or fields change, so that half-finished requests of the older version
are refused instead of misread.

## Resume a question

`source_unavailable` and `budget_exhausted` answers can be resumed by their `request_id`:

```python
answer = rag.ask("How much annual leave?", scope=scope)
if answer.status == "source_unavailable":
    answer = rag.resume(answer.request_id, scope=scope)
```

After a crash the caller has no answer and so no id. Send your own id with the question, 8 to 100 letters, digits, `_`
or `-`, and never reuse it:

```python
rag.ask("How much annual leave?", scope=scope, request_id="order-page-7f3a91c2")
```

- API: `request_id` in `POST /ask`, then `POST /requests/{request_id}/resume`.
- Command line: `rag ask "…" --request-id ID --scope scope.json`, then `rag resume ID --scope scope.json`.

Any server that shares the PostgreSQL database can resume the question, with these rules:

- The scope must be the same as in the first attempt. Otherwise the request is unknown.
- The settings and the package version must be the same. The `api`, `chat_page`, `streaming`, `tracking`,
  `monitoring`, `feedback` and `evaluation` sections may differ.
- After a crash, wait until the first attempt could no longer be running: `limits.request_deadline_seconds` plus
  30 seconds. Until then the reply is HTTP 429.
- Each attempt gets a new deadline and a new allowance of model calls. Tokens, time and trace are added up in one audit
  row, and `attempts` counts them. The tokens of the one step that a crash interrupted are lost.
- Evidence from finished steps is reused, so live data can be as old as `resume_hours`. Its `fetched_at` time is
  given to the model. A document deleted since then can still be quoted.
- A finished question, or one refused by a rule, cannot be resumed. HTTP 422 says so.

## Settings

```yaml
tracking:
  resume_hours: 1   # RAG_RESUME_HOURS in .env; up to 168, and 0 switches saving off
```

Saved steps contain the question, the evidence and the draft answer. They are deleted as soon as the question is
finished or its chat is deleted. Steps of a question that nobody resumed are deleted after `resume_hours`, by the
hourly cleanup. With `tracking.store_text: false` nothing is saved, and questions cannot be resumed.

Saving costs about 20 ms per question on a local PostgreSQL 17.

LangGraph creates its own tables: `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` and `checkpoint_migrations`.
They do not use `tracking.namespace`. Another LangGraph application can share them. To separate them, choose a schema in
the address: `postgresql://…/database?options=-csearch_path%3Drag`.

LangGraph can send runs to LangSmith. That happens only if you set LangSmith's own variables, such as
`LANGSMITH_TRACING=true`. Then questions and evidence leave your servers.
