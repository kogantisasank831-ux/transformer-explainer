# Search again and answer again

Two optional checks that stop weak answers. Both are off by default and try once more, or up to 3 times if you say so.

| Check | When it fails | After the last try |
|---|---|---|
| Is what the search found good enough? | Search again in other words | "No adequate evidence was found", unless SQL or the few files have an answer |
| Does the answer fit the question? | Write the answer again, with the reason | The answer is withheld |

## 1. Is what was found good enough?

```yaml
# config/search.yaml
relevance_scoring_enabled: true
relevance_method: reranker     # who judges: reranker, ai, similarity or keyword
relevance_min_score: 0.5       # results below this are left out
query_rewrite_enabled: true    # search again when no result is left
query_rewrite_attempts: 3      # 1 to 3; the default is 1
```

The search still finds documents by words, by meaning or both. This setting only decides who judges them:

| `relevance_method` | How it judges | Needs | Cost for each search |
|---|---|---|---|
| `reranker` | A small model reads the question and the passage together. Our first choice | `reranking_enabled`, `reranking_model` | No AI call; runs on your computer |
| `ai` (default) | The AI model grades the passages | An AI model | One call for up to 20 passages |
| `similarity` | How close question and passage are in meaning. A passage on the same subject can score high without the answer | `embedding_enabled` | One call to the embedding model, or more for small batches |
| `keyword` | The score of the keyword search itself | `search_method: keyword` | Nothing |

**The lowest score.** For the first three it is a number from 0 to 1. 0.5 is a place to start, not a measured value: the right one
depends on the model and your documents, and similarity often needs a higher one. Try it on questions whose answer you know.

**`keyword` has no fixed scale.** A BM25 score depends on the words of the question and on all your documents, so 8 can be good for one
question and poor for another. PostgreSQL and MariaDB use scores of their own instead of BM25. Look at the scores that
`rag retrieve` shows before you choose a number, and choose again when you change the search database.

**Each try is a different search.** The AI gets the searches that failed and writes another one, with synonyms or broader
words. It stops early when it repeats itself. Results of every try are judged by the original question. Access lists
and filters are the same in every try. Data from SQL is not judged and not fetched again.

## 2. Does the answer fit the question?

```yaml
# config/quality.yaml
answer_check_enabled: true
answer_check_method: relevance   # or claim_support
escalation_enabled: true         # write it again when the check fails
escalation_attempts: 3           # 1 to 3; the default is 1
escalation_model:                # a stronger model; empty: the AI model
```

| `answer_check_method` | What it checks |
|---|---|
| `claim_support` (default) | Every statement is supported by its sources, and every part of the question is answered. Stricter, and it reads all the evidence |
| `relevance` | Only that the answer is about the question. Cheaper, and it also checks answers from [what the model knows](ROUTING.md) |

- `claim_support` already includes what `relevance` looks at, so there is no need for both.
- `relevance` does not check that the answer is true. The check that it names its sources (`require_sources`) stays on.
- An answer that openly says that the information is missing passes `relevance`: writing it again would not find more.
- Writing again uses the same evidence. To look for missing evidence before writing, use `evidence_check_enabled` and
  `followup_search_enabled`.
- If the reply of the check cannot be read, the answer is withheld.
- With [streaming](STREAMING.md), the words wait until the check has passed.

## Answers that are too long

An answer that reaches `ai_max_tokens` (1024 by default) stops in the middle of a sentence. In `config/model.yaml`:

```yaml
cut_off_answers: warn
```

| `cut_off_answers` | What happens |
|---|---|
| `warn` (default) | The answer is shown with a note under it that the end is missing |
| `enforce` | The answer is withheld, with the status `cut_off`. With `escalation_enabled` a shorter one is written first |
| `ignore` | Nothing: the answer looks as if it were whole |

- With `warn` and `enforce`, `cut_off` is true in the result, so that your application can show its own message.
- With `enforce`, [streaming](STREAMING.md) holds the words back, because only the end shows whether the answer is whole.
- The other checks still apply. An answer that is cut before it names its source is withheld for that reason, and the
  message then says that it was cut off too. The same goes for JSON answers.
- This looks at the answer only, not at plans, grades or SQL. Those are refused when they are incomplete and cannot be read.
- To get longer answers, raise `ai_max_tokens`.

## What it costs

One search with `ai` and one answer with a check are 3 model calls. In the worst case, with 3 more tries for both, they
are 15. Planned questions can search several times. `max_model_calls` (24) and `request_seconds` (120) in
`config/model.yaml` stop every question, and the reply then says that the limit was reached. That is why 1 is the default.

In `rag.yaml` the sections are `retrieval_scoring` (`method`, `threshold`), `retrieval.recovery` (`max_attempts`, and
`min_hits`: how many good results are enough), `confidence` (`method`, `min_relevance_score`) and `escalation`.
There the AI judge is called `llm_relevance` and the keyword score `raw`.
