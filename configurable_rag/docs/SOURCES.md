# Where answers come from

A project needs at least one of these three sources, and can use several together. Nothing is on until you switch it
on. Only document search needs a search database and ingestion.

| Source | Use it when | Switch | Ingestion |
|---|---|---|---|
| Business data | The facts are in MariaDB, MySQL or PostgreSQL | `RAG_MARIADB_ENABLED`, `RAG_MYSQL_ENABLED` or `RAG_BUSINESS_POSTGRES_ENABLED` | No |
| Context files | You have a few files, up to about 25 pages together | `RAG_CONTEXT_FILES_ENABLED` | No |
| Document search | There are many or long documents, or people may see different ones | `RAG_SEARCH_ENABLED` | Yes, see [INGESTION.md](INGESTION.md) |

## SQL only

```bash
RAG_POSTGRES_URL=postgresql://...     # chats and audit trail, always needed
RAG_AI_MODEL=openai/your-model
RAG_MARIADB_ENABLED=true
RAG_MARIADB_URL=mysql://reader:password@host:3306/shop
```

Write the queries that may run in `queries.yaml`. The AI picks one for each question and fills in its values. Without
an AI model, call them directly: `rag tool stock --parameters values.json`.

## Context files

The AI reads these files whole with every question, so nothing is split, saved or searched.

```bash
RAG_CONTEXT_FILES_ENABLED=true
RAG_CONTEXT_FOLDER=context
RAG_FILE_TYPES=md,txt,pdf,docx        # only the types you want to convert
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
