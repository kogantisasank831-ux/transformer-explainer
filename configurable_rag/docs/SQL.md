# SQL: yours, the AI's or both

`sql_mode` in `config/sql.yaml` decides which SQL may answer questions:

| `sql_mode` | What runs |
|---|---|
| `approved` (default) | Only the queries you wrote. The AI picks one and fills in its values |
| `ai` | Only SQL that the AI writes for each question, by your rules and for the tables you list |
| `both` | Your queries first. The AI writes SQL only when none of them gives the data |

Everything it needs is in two files. Database addresses are in `.env`.

```yaml
# config/sql.yaml
mariadb_enabled: true
sql_mode: both
sql_rules: |
  Revenue is the sum of paid orders.
  The financial year starts on 1 April.
```

```yaml
# config/queries.yaml
tools:                          # used by approved and both
  stock:
    source: mariadb
    description: How many pieces of an item are in stock
    sql: SELECT name, quantity FROM stock WHERE name = :item     # or query_file: queries/stock.sql
    parameters:
      item: {type: string}

tables:                         # used by ai and both
  mariadb:
    orders:
      description: One row for each order
      columns:
        customer_id: Who ordered
        status: "paid, open or cancelled"
        amount: In euro
      scope: {customer_id: customer_id}     # optional: only the rows of the person who asks
```

`source`, and the name under `tables`, is `mariadb`, `mysql` or `postgresql`. `rag tables` prints every table and column
of your databases, to copy the ones you need. Good descriptions matter most: the AI sees only them, not the data.

Try it before you use it. This shows the SQL and its rows:

```bash
rag sql "What did we earn in November?"
```

The settings `sql_model`, `sql_max_rows`, `sql_seconds` and `sql_repairs` choose another model for writing SQL, the
most rows, the longest time and how often the AI may correct a query. In the mode `ai`, the queries under `tools` cannot be
called either, except to copy rows into the document search.

## What AI-written SQL can do

The package never runs the AI's text itself. It reads the text into its parts, refuses everything that is not on a list
of allowed parts, and runs a query that it writes from the rest:

- One `SELECT` only. No changes, no other statements, no system tables.
- Only the listed tables and columns. Each table is replaced by a subquery with just those columns, so `SELECT *` cannot
  show more.
- With `scope`, only rows whose column equals the trusted value of the person who asks. The AI cannot change it.
  Without that trusted value, no query runs.
- Only common functions. Functions that wait, read files or change settings are refused.
- Read-only transaction, time limit and row limit.

A refused query, or one that the database does not accept, goes back to the AI once with the reason. The audit trail keeps
every attempt when texts are saved.

## What to know

- **A query can be allowed and still be wrong.** The AI can misread a column. For numbers that matter, write the query
  yourself and use `approved` or `both`.
- Give the package a database user that may only read, and only these tables. The checks above come on top of that.
- `scope` is needed on every table with rows of different people. A table without it is open to everyone who can ask.
- A question costs one or two more model calls. Results pass the guardrails for documents.
- Recursive queries, `LATERAL`, `UNNEST`, JSON functions and backslashes are refused. Write such queries under `tools`.
