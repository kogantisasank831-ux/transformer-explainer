# Settings in .env

The easiest way is the setup page: open [setup.html](../setup.html) in a browser, choose the parts, and download the
file. The page works offline and sends nothing anywhere. It shows what is still missing, the commands that follow,
and can load an existing `.env` to change it. `rag setup` writes the page again after you add a setting of your own to
`SETTINGS` in `src/configurable_rag/settings.py`; how the page shows it is set in `setup_page.py`.

To write it by hand, put a file named `.env` in a folder, together with your query files if you use business data. That folder is all the
package needs; `rag.yaml` is optional.

```bash
mkdir my-rag && cd my-rag
rag env > .env      # every setting, with its meaning; fill in RAG_POSTGRES_URL and switch on a source
rag check           # tests every connection and says what is wrong
rag init
rag ingest handbook.md   # with RAG_SEARCH_ENABLED=true; or rag convert handbook.pdf with context files
rag ask "How much annual leave do I get?"
```

`RAG_POSTGRES_URL` is required, and at least one source for answers: a business database, `RAG_CONTEXT_FILES_ENABLED` or
`RAG_SEARCH_ENABLED`. [SOURCES.md](SOURCES.md) helps to choose. `rag check` names the `pip install` extra when a chosen part needs one, and `rag extras` lists all of them. Add `RAG_AI_MODEL` to get answers instead of rows or search results. The complete list is
in [examples/starter/.env.example](../examples/starter/.env.example), next to example query and field files.

## Choosing parts

| To use | Set |
|---|---|
| A few files, without search | `RAG_CONTEXT_FILES_ENABLED=true`; see [SOURCES.md](SOURCES.md#context-files) |
| Search in documents | `RAG_SEARCH_ENABLED=true`. The rows about documents below need it |
| MariaDB for documents | `RAG_SEARCH_DATABASE=mariadb` and `RAG_SEARCH_MARIADB_URL`; see [below](#documents-in-mariadb) |
| Guardrails | `RAG_GUARDRAILS_ENABLED=true` and the rules you want; see [GUARDRAILS.md](GUARDRAILS.md) |
| Elasticsearch or Qdrant for documents | `RAG_SEARCH_DATABASE=elasticsearch` and `RAG_ELASTICSEARCH_URL`, or the same for `qdrant` |
| Live data from MariaDB | `RAG_MARIADB_ENABLED=true`, `RAG_MARIADB_URL` and a query in `queries.yaml` |
| Search by meaning | `RAG_EMBEDDING_ENABLED=true`, the model and its dimensions; PostgreSQL also needs `CREATE EXTENSION vector` |
| PDFs, scans, Office files, another way to split | `RAG_FILE_TYPES` and the settings in [INGESTION.md](INGESTION.md) |
| Documents sent to the API | `RAG_API_DOCUMENTS_ENABLED=true` |
| Follow-up questions | `RAG_CHAT_ENABLED=true` |
| Answer checks | `RAG_ANSWER_CHECK_ENABLED=true` |

Set a switch to `false`, or leave its line empty, to turn the part off. Connection details of a part that is off are
ignored, so you can switch back without typing them again. Changing the search database does not move documents:
run `rag init` and ingest them again.

## Databases on your own computer

With "Start one here with Docker", the page adds `COMPOSE_PROFILES` and `LOCAL_POSTGRES_PASSWORD` to the file, and
`docker compose up -d --wait` starts PostgreSQL, MariaDB, Elasticsearch or Qdrant from `compose.yaml`. They accept connections
from that computer only. For production, use your own servers.

## Rules

- A misspelled name in `.env`, or a part without the part it depends on, stops the start and names the setting.
- Variables set on the server win over `.env`.
- With both files, `.env` wins over `rag.yaml`, and `rag.yaml` keeps everything `.env` does not mention. Use it for
  details without a setting, such as load balancing between deployments.
- Put values with spaces, quotes or `#` between single quotes. Percent-encode special characters in the password of a
  database address: `p@ss` becomes `p%40ss`.
- Chats need to know who is asking. The API uses `RAG_API_SCOPE`; Python and command-line callers pass a scope with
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
