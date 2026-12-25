# Start here

You need Python 3.12 or 3.13. Docker is needed only if the databases should run on this computer.

1. **Choose your parts.** Open `setup.html` in a browser and pick what you want. PostgreSQL is always
   required, and one source for answers: business data through SQL, a few files, or document search.
   Download the settings and put `rag-settings.zip` in this folder. No need to unzip it.
   For business data, first fill in `config/queries.yaml`: your own SQL queries, the tables that the AI may read, or
   both. `python3 start.py tables` prints every table to start from. See [docs/SQL.md](docs/SQL.md).
2. **Set up.** Open a terminal in this folder. This puts the settings in place, installs what you chose, starts the databases you asked for and
   tests every connection:

   ```bash
   python3 start.py
   ```

   On Windows, type `py` instead of `python3`.
3. **Add what you chose.** Skip the lines for parts that are off. The page lists the right ones for you.

   - AI-written SQL: see what the AI writes with `python3 start.py sql "Your question"`.
   - A few files: put them in the folder `context` and turn them into Markdown. For the example:

     ```bash
     python3 start.py convert documents/example.md
     ```

   - Document search: ingest your documents. For the example:

     ```bash
     python3 start.py ingest documents/example.md
     ```

4. **Ask.**

   ```bash
   python3 start.py ask "How much annual leave do I get?"
   ```

   With document search and no AI model, search instead: `python3 start.py retrieve "annual leave"`.

   With follow-up questions on, say who is asking and in which chat:
   `python3 start.py ask "..." --session-id first --scope examples/data/user.json`.

## Change something

| To | Do |
|---|---|
| Change a setting | Edit its file in the folder `config`. Every line says what it does. Passwords and keys are in `.env` |
| Change it on the page | Open `setup.html`, load `.env` and the files in `config` with "Change existing settings", download again and rerun `start.py` |
| Choose who writes the SQL: you, the AI or both | `sql_mode` in `config/sql.yaml`; see [docs/SQL.md](docs/SQL.md) |
| Choose when guardrails run | `guardrail_stages` in `config/guardrails.yaml`; see [docs/GUARDRAILS.md](docs/GUARDRAILS.md) |
| Send each kind of question its own way: SQL, documents or what the AI knows | `question_routing_enabled` in `config/quality.yaml`, routes in `config/routes.yaml`; see [docs/ROUTING.md](docs/ROUTING.md) |
| Plan before answering, and choose the model for it | `planning_enabled` and `planning_model` in `config/quality.yaml` |
| Let one lookup use the result of another | `planning_steps_enabled` in `config/quality.yaml`; see [docs/ROUTING.md](docs/ROUTING.md) |
| Choose between SQL, a few files and document search | See [docs/SOURCES.md](docs/SOURCES.md) |
| Let only some people see a document | `access_enabled` in `config/search.yaml`; see [docs/ACCESS.md](docs/ACCESS.md) |
| Filter by your own fields | Edit `config/fields.yaml` and set `fields_file: config/fields.yaml` in `config/ingestion.yaml` |
| Change the code | Edit `src/configurable_rag`. Changes work at once, without installing again |
| Read PDFs, scans or Office files, or split differently | See [docs/INGESTION.md](docs/INGESTION.md) |
| Ask on a chat page in your browser | Switch it on in `setup.html`, then run `python3 start.py chat`; see [docs/STREAMING.md](docs/STREAMING.md) |
| Search or answer again when the result is weak | See [docs/RETRIES.md](docs/RETRIES.md) |
| Show answers while they are written | `streaming_enabled` in `config/service.yaml`; see [docs/STREAMING.md](docs/STREAMING.md) |
| Start the HTTP API | Switch it on in `setup.html`, then run `python3 start.py serve` |
| Stop the databases | `docker compose stop`. Your data stays |

After changing the search database, the embedding model or the fields, ingest your documents again.

## If something fails

- `start.py` stops at the first problem and names it. Correct it in the file it names and run `start.py` again.
- "password authentication failed" after a new download: the database in Docker keeps its first password. Copy
  `.env` from the old folder.
- "port is already allocated": another program uses port 5433, 9200 or 6333. Stop it, or change the port in both
  `compose.yaml` and `.env`.

`.env` contains passwords: do not share it or commit it. More in [docs/ENV.md](docs/ENV.md) and [README.md](README.md).
