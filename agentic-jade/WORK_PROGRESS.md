# Current work: agentic-jade

Status: `active`. First version is on branch `claude/project-thread-8s11jm`, waiting for the owner's review. Gate: G4, conditional.

Waiting for the owner: Q-005, whether a first run should ignore the 5% rule.

Known gaps: no run with the real Claude API, no real simulator (the plant is invented), a simulation that hangs is not stopped, DLLs are untested.

Next action: the owner wants to test once everything is built. Then, with credentials, run `agentic-jade bench --advisor claude --repeats 5` and add the result to `docs/BENCHMARK.md`.
