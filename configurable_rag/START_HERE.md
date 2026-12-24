# Start here

You need Python 3.12 or 3.13. Docker is needed only if the databases should run on this computer.

1. **Choose your parts.** Open `setup.html` in a browser and pick what you want. PostgreSQL is always
   required, and one source for answers: business data through SQL, a few files, or document search.
   Download the `.env` file and put it in this folder.
2. **Set up.** Open a terminal in this folder. This installs what you chose, starts the databases you asked for and
   tests every connection:

   ```bash
   python3 start.py
   ```

   On Windows, type `py` instead of `python3`.
3. **Add what you chose.** Skip the lines for parts that are off. The page lists the right ones for you.

   - Business data: write the SQL queries in `queries.yaml`.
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
| Change a choice | Open `setup.html`, load your `.env` with "Change an existing .env file", download it again and rerun `start.py` |
| Read your business data | Write the SQL queries in `queries.yaml` and the `queries` folder. Nothing else can run |
| Choose between SQL, a few files and document search | See [docs/SOURCES.md](docs/SOURCES.md) |
| Filter by your own fields | Edit `fields.yaml` and set `RAG_FIELDS_FILE=fields.yaml` |
| Change the code | Edit `src/configurable_rag`. Changes work at once, without installing again |
| Read PDFs, scans or Office files, or split differently | See [docs/INGESTION.md](docs/INGESTION.md) |
| Start the HTTP API | Switch it on in `setup.html`, then run `python3 start.py serve` |
| Stop the databases | `docker compose stop`. Your data stays |

After changing the search database, the embedding model or the fields, ingest your documents again.

## If something fails

- `start.py` stops at the first problem and names it. Correct the choice in `setup.html` and run `start.py` again.
- "password authentication failed" after a new download: the database in Docker keeps its first password. Copy
  `.env` from the old folder, or load it in `setup.html`.
- "port is already allocated": another program uses port 5433, 9200 or 6333. Stop it, or change the port in both
  `compose.yaml` and `.env`.

`.env` contains passwords: do not share it or commit it. More in [docs/ENV.md](docs/ENV.md) and [README.md](README.md).
