# D-20261224-02: Keep secrets in env and all other settings in one file per part

- Date: 2026-12-24
- Status: accepted
- Decided by: Sasank (owner); the file names and the order are Claude's design
- Related IDs: RAG-013, RAG-014, RAG-040
- Supersedes: none

## Context
One `.env` held all settings, including long prompts. The owner wants only keys in `.env` and the rest in separate files,
as in a ConfigMap, for ingestion, guardrails and other parts.

## Options considered
- Split `rag.yaml` into files: its nested names are hard for a person who only fills in a few choices.
- Keep the short names of `.env` and give each a file: one list of settings serves files, page and variables.

## Decision
`config/<part>.yaml` with the short names. Variables win over `.env`, then `config`, then `rag.yaml`. A secret in `config`
stops the start.

## Consequences
An old `.env` keeps working. A new setting needs a file in `SETTINGS`. `advanced` in any file reaches the nested names.
