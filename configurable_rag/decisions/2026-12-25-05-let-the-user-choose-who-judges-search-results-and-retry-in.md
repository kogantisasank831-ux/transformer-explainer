# D-20261225-05: Let the user choose who judges search results and retry in other words

- Date: 2026-12-25
- Status: proposed
- Decided by: Sasank (owner) asked for both retries, up to three tries, and all ways of judging as a choice; the details are Claude's design
- Related IDs: RAG-060, RAG-061, RAG-062, RAG-063
- Supersedes: none

## Context
The owner asked for a threshold on the retrieval score that searches again, and a check that the answer fits the question that
writes again, each up to three times. The package already had both in part: a score threshold and a rewrite when nothing was
left, and an answer check with a stronger model. The threshold had no setting, every rewrite could repeat the same search,
AI scoring took one call for each of 20 candidates out of a limit of 24, and writing again needed a second model.

## Options considered
- New retry steps in the workflow: a second mechanism next to the one that exists.
- Only a threshold on the BM25 score: no fixed scale, so one number does not suit every question.
- Extend the existing recovery and escalation, and let the user choose the judge: chosen.
- Search again when an answer does not fit: the evidence was already judged, and the evidence check does this before writing.

## Decision
One setting names the judge: reranker, AI, similarity or keyword score. Each try gets the failed searches and must differ. The AI
grades up to 20 passages in one call. The answer check has a second, cheaper method that looks only at relevance. Both retries
are off by default, with one try, and three at most. After the last try nothing is guessed.

## Consequences
The threshold 0.5 is a starting point, not measured. A project that used AI scoring now pays one call instead of 20, and its
prompt changed, so its threshold needs another look. Revisit the defaults after the first run with a real model.
