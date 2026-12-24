# Run history

Code: `adapters/sqlite_history.py`, `core/optimizer.py`. Schema: `contracts/run_history.sql`.

- **BR-HIST-001** (accepted): every run is stored with its settings, decisions, result and up to ten distinct best points.
- **BR-HIST-002** (proposed): a run that breaks off is stored as `interrupted` with what it found, and can be reused.
