# Where answers come from

A project needs at least one of these three sources, and can use several together. Nothing is on until you switch it
on in the folder `config`; see [ENV.md](ENV.md). Only document search needs a search database and ingestion.

| Source | Use it when | Switch | Ingestion |
|---|---|---|---|
| Business data | The facts are in MariaDB, MySQL or PostgreSQL | `RAG_MARIADB_ENABLED`, `RAG_MYSQL_ENABLED` or `RAG_BUSINESS_POSTGRES_ENABLED` | No |
| Context files | You have a few files, up to about 25 pages together | `RAG_CONTEXT_FILES_ENABLED` | No |
| Document search | There are many or long documents, or people may see different ones | `RAG_SEARCH_ENABLED` | Yes, see [INGESTION.md](INGESTION.md) |

## SQL only

In `.env`: `RAG_POSTGRES_URL` for chats and the audit trail, always needed, and `RAG_MARIADB_URL` for your data. In
`config`: `mariadb_enabled: true` in `sql.yaml` and `ai_model` in `model.yaml`.

Then choose who writes the SQL: you, the AI by your rules, or both. [SQL.md](SQL.md) shows how. Without
an AI model, write the queries yourself and call them directly: `rag tool stock --parameters values.json`.

## Context files

The AI reads these files whole with every question (with [question routes](ROUTING.md), only on routes that use `files`), so nothing is split, saved or searched.

```yaml
# config/context.yaml
context_files_enabled: true
context_folder: context
# config/ingestion.yaml
file_types: [md, txt, pdf, docx]      # only the types you want to convert
```

1. Put the files in the folder `context`.
2. Run `rag convert`. Each PDF, Word, PowerPoint, Excel, CSV, HTML or picture gets a Markdown file next to it.
   `.md` and `.txt` files are used as they are.
3. Read the `.md` files and correct them if needed. This is exactly what the AI sees.
4. Ask. A change to a file counts from the next question on.

- `rag convert handbook.pdf` converts a file from elsewhere into the folder. In Python: `rag.convert_files(["handbook.pdf"])`.
- After changing an original, convert it again: `rag convert context/handbook.pdf --replace`. Without `--replace` an
  existing `.md` file is never overwritten, so your corrections are safe.
- The methods for reading are the ones in [INGESTION.md](INGESTION.md#reading): `RAG_PDF_METHOD`, `RAG_IMAGE_METHOD` and
  `RAG_OFFICE_METHOD`. The splitting settings are not used.
- All files together may have `RAG_CONTEXT_MAX_CHARS` characters (60,000). With more, or with a file that is not
  converted yet, questions stop with a message: a part is never left out silently. Raise the limit only if your model
  can read that much. Every question pays for the whole text, so beyond the limit document search is usually cheaper.
- **Everyone who can ask sees these files.** Document fields and access rules apply only to document search. Keep
  confidential files out, or use the search.
- Guardrails for documents apply. The AI rules check each text once for as long as the program runs, in calls of their
  own that do not count toward `RAG_MAX_MODEL_CALLS`. From the command line that is once for each question.
- Answers name the file as their source, not the page.

In `rag.yaml`:

```yaml
context_files:
  enabled: true
  folder: context
  max_chars: 60000
```
