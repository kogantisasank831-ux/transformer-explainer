# D-20261225-04: Hold back streamed words until checks pass and keep the chat page local

- Date: 2026-12-25
- Status: proposed
- Decided by: Sasank (owner) asked for the chat page and streaming, optional and off by default; the details are Claude's design
- Related IDs: RAG-056, RAG-057, RAG-058, RAG-059
- Supersedes: none

## Context
Guardrails, the answer check, the JSON format and the source check read the finished answer and can change or refuse it. Words
shown earlier cannot be unread. The package has no logins and trusts the calling application to name the person, so a page
where anybody types a name would bypass the lists of people.

## Options considered
- Show every word at once and take back what is refused: shows personal data and blocked content.
- Check sentence by sentence: a rule or a score about the whole answer can still fail later.
- Hold the words back whenever a check needs the whole answer, and show the steps meanwhile: chosen.
- Serve the chat page from the API, for everybody: needs logins, or the API key in the browser.
- A chat page on the same computer, for the person who can read `.env` anyway: chosen.

## Decision
Words are shown live only if no check of the finished answer is on. The source check, which is on by default and is about quality,
can be left out of this by a setting; a refused answer is then taken back. `rag chat` listens on 127.0.0.1 only, makes
a new key at every start, and takes the person from the command line.

## Consequences
With the default settings the steps are live and the answer appears whole. A chat for other people has to be built into an
application with its own logins. A new check of the finished answer must be added to `waits_for`.
