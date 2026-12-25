# Current work: agentic-jade

Status: `active`. First version is on branch `claude/project-thread-8s11jm`, waiting for the owner's review. Gate: G4, conditional.

Known gaps: no run with a real language model, no real simulator (the plant is invented), a simulation that hangs is not stopped, DLLs are untested.

Next action: the owner wants to test once everything is built. Then, with credentials, run `agentic-jade bench --advisor claude --repeats 5` (or `--advisor llm`) and add the result to `docs/BENCHMARK.md`.
