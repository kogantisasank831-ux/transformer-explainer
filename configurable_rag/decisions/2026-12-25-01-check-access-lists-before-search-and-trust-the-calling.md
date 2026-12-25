# D-20261225-01: Check access lists before search and trust the calling application for identity

- Date: 2026-12-25
- Status: accepted
- Decided by: Sasank (owner) asked for names and RFQ ids as metadata, checked before the search; the details are Claude's design
- Related IDs: RAG-043, RAG-044, RAG-045, RAG-046, RAG-047
- Supersedes: none

## Context
A document such as an RFQ may be meant for a few people. The package has no logins, because many projects reuse it.

## Options considered
- A table of permissions in PostgreSQL: easy to change, but a second place to keep in step with the documents.
- A list of names in the metadata of each document, as the owner described: one place, and every search database can filter on it.

## Decision
The list is metadata. A record named in the question is looked up first, and a refusal stops before any search or model.
Every search is filtered by the list as well. The application names the person: `scope` in Python, `X-RAG-User` in the API.

## Consequences
Changing a list means adding the document again. Whoever holds the API key can name any person, so it stays on a server.
Context files and SQL are not covered by the lists. Switching access on changes the index, so documents are added again.
