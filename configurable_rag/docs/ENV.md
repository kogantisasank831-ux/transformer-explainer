# Settings

Passwords and keys are in `.env`. Everything else is in the folder `config`, one file for each part:

| File | What it sets |
|---|---|
| `config/sql.yaml` | Business databases, who writes the SQL; see [SQL.md](SQL.md) |
| `config/queries.yaml` | Your SQL queries, and the tables that the AI may read |
| `config/context.yaml` | A few files that the AI reads whole; see [SOURCES.md](SOURCES.md) |
| `config/search.yaml` | Document search, embeddings, reranking |
| `config/ingestion.yaml` | How documents are read and split; see [INGESTION.md](INGESTION.md) |
| `config/fields.yaml` | Your own document fields and access rules |
| `config/model.yaml` | The AI model, its backup and its limits |
| `config/quality.yaml` | Answer checks, question routing, planning, JSON answers |
| `config/routes.yaml` | Your question routes, see [ROUTING.md](ROUTING.md) |
| `config/guardrails.yaml` | Which guardrails run, when, and with which prompts; see [GUARDRAILS.md](GUARDRAILS.md) |
| `config/chat.yaml` | Follow-up questions |
| `config/service.yaml` | HTTP API, metrics, feedback |
| `config/tracking.yaml` | Chat history and audit trail in PostgreSQL |

**One name in two forms.** The guides write settings as variables, such as `RAG_TOPIC_PROMPT`. In a file it is the same
name in small letters without `RAG_`: `topic_prompt`.

## Making the files

- **Setup page:** open [setup.html](../setup.html), choose the parts and download `rag-settings.zip` into the package
  folder. `start.py` puts the files in place. The page works offline and sends nothing anywhere.
- **By hand:** the download has the folder `config` with every setting, its meaning and its default. Everything is off.

In a folder of your own:

```bash
mkdir my-rag && cd my-rag
rag config          # writes config/ with every setting
rag env > .env      # every secret; fill in RAG_POSTGRES_URL
rag check           # tests every connection and says what is wrong
rag init
rag ask "How much annual leave do I get?"
```

`RAG_POSTGRES_URL` is required, and at least one source for answers; [SOURCES.md](SOURCES.md) helps to choose.
`rag check` names the `pip install` extra when a chosen part needs one, and `rag extras` lists all of them.

## Choosing parts

| To use | Set |
|---|---|
| A few files, without search | `context_files_enabled: true` in `context.yaml` |
| Search in documents | `search_enabled: true` in `search.yaml`. The rows about documents below need it |
| MariaDB, Elasticsearch or Qdrant for documents | `search_database` in `search.yaml`, and the address in `.env`. For MariaDB see [below](#documents-in-mariadb) |
| Live data from MariaDB | `mariadb_enabled: true` in `sql.yaml`, `RAG_MARIADB_URL` in `.env`, and `queries.yaml` |
| SQL written by the AI | `sql_mode: ai` or `both` in `sql.yaml`, and `tables` in `queries.yaml` |
| Guardrails | `guardrails_enabled: true` and the rules you want in `guardrails.yaml` |
| Documents that only some people may see | `access_enabled: true` in `search.yaml`; see [ACCESS.md](ACCESS.md) |
| Search by meaning | `embedding_enabled: true`, the model and its dimensions in `search.yaml`; PostgreSQL also needs `CREATE EXTENSION vector` |
| PDFs, scans, Office files, another way to split | `file_types` and more in `ingestion.yaml` |
| Follow-up questions | `chat_enabled: true` in `chat.yaml` |
| Answer checks | `answer_check_enabled: true` in `quality.yaml` |

Set a switch to `false` to turn the part off. Details of a part that is off are ignored, so you can switch back without
typing them again. Changing the search database does not move documents: run `rag init` and ingest them again.

## In containers

Mount `config` as a ConfigMap or volume and pass the secrets as variables. Any setting can be a variable too: with
`RAG_SEARCH_RESULTS=8` set on the server, `search_results` in the file is ignored.

## Finer details

Every file can have a part `advanced`, with the names from [CONFIGURATION.md](CONFIGURATION.md). For example, in
`config/guardrails.yaml`:

```yaml
advanced:
  guardrails:
    custom:
      prices: {enabled: true, model: ai, prompt: Never promise a discount., applies_to: [answer], threshold: 0.8}
```

## Databases on your own computer

With "Start one here with Docker", the page adds `COMPOSE_PROFILES` and `LOCAL_POSTGRES_PASSWORD` to the file, and
`docker compose up -d --wait` starts PostgreSQL, MariaDB, Elasticsearch or Qdrant from `compose.yaml`. They accept connections
from that computer only. For production, use your own servers.

## Rules

- A misspelled name or file, a secret in `config`, or a part without the part it depends on stops the start with a
  message that names it.
- Variables set on the server win over `.env`, `.env` wins over `config`, and `config` wins over `rag.yaml`.
- `rag.yaml` is optional, for projects that want one file. With it, keep only the lines in `config` that should win.
- An empty line means the default. A list that must not be empty is refused as `[]`.
- In `.env`, put values with spaces, quotes or `#` between single quotes. Percent-encode special characters in the password of a
  database address: `p@ss` becomes `p%40ss`.
- Chats need to know who is asking. The API uses `api_scope` in `service.yaml`; Python and command-line callers pass a scope with
  `user_id`.
- Keep `.env` out of git: it contains passwords. One Python process should use one folder.

`rag check` calls each AI model once, which can cost a fraction of a cent. `rag check --skip-models` does not.

## Documents in MariaDB

Needs MariaDB 11.8 or later, and a user that may create tables. MySQL has no vector index and is refused.
`RAG_SEARCH_MARIADB_URL` is separate from `RAG_MARIADB_URL`, the business database, because that one is usually
read-only. Both may point to the same server. PostgreSQL still keeps the chats and the audit trail.

The databases that `compose.yaml` starts have the right server settings. On your own server, set these two;
`rag check` says when one is missing:

| Server setting | Default | Why |
|---|---|---|
| `mhnsw_max_cache_size=1G` | 16 MB | Memory for the fast vector index. With too little, MariaDB misses close matches without an error. The package then compares every passage instead: the results are right, but slower |
| `innodb_ft_min_token_size=1` | 3 | Lets keyword search find short words such as HR. Set it before the first document is added |
