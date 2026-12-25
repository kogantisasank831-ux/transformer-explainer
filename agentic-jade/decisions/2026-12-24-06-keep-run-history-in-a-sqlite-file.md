# D-20261224-06: Keep run history in a SQLite file

- Date: 2026-12-24
- Status: proposed (2026-12-24)
- Decided by: proposed by Claude; owner Sasank has not reviewed it
- Related IDs: BR-HIST-001
- Supersedes: none

## Context
Runs must be remembered between processes on one machine.

## Options considered
- SQLite: part of Python, safe with several processes, one file. Chosen.
- JSON lines: simpler, but needs own locking and lookup.
- Database server: not needed for one user.

## Decision
One table, with the full record as JSON beside the columns used for lookup.

## Consequences
`RunHistory` is a protocol, so a shared database can replace it without touching the core.
