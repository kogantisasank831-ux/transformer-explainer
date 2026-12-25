# D-20261224-01: Check AI-written SQL with a parser and run only regenerated SQL

- Date: 2026-12-24
- Status: accepted
- Decided by: Claude, as the design for the SQL modes that the owner asked for
- Related IDs: RAG-037, RAG-038, RAG-039
- Supersedes: none

## Context
The owner wants the AI to write SQL, alone or next to approved queries. The text of a model cannot be trusted: a question
or a document can steer it. The package must keep its rule that people see only the rows of their own scope.

## Options considered
- Read-only database user and transaction only: simple, but shows every table and all rows of other people.
- Search the text for forbidden words: easy to get around.
- Parse with sqlglot and allow only known parts: one more optional library, and some valid queries are refused.

## Decision
Parse, refuse everything that is not on an allow-list, replace each table by a subquery with the listed columns and the
trusted scope, and run the SQL written from that tree. A read-only transaction, time limit and row limit stay in place.

## Consequences
New SQL syntax needs an entry in the allow-list and a hostile test. `sqlglot` is pinned to a tested minor version, because
its tree can change. The checks do not show whether a query answers the question. Revisit after the test with a real model.
