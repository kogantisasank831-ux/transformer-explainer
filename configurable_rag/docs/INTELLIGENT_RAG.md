# Intelligent retrieval — 0.3

This release adds the three agreed decision features: a question planner, an evidence checker, and bounded
follow-up document searches. They use the existing LiteLLM gateway and Pydantic. No new library is required.
Each feature is off when its section is absent or `enabled: false`.

## What happens

1. **Plan:** break the question into requirements, choose document queries and approved live SQL tools.
2. **Clarify:** if the user must supply a missing identifier or date, ask a question before executing the plan.
3. **Collect:** run the selected queries with the caller's existing filters and trusted scope.
4. **Check:** assess each requirement against actual evidence; identify gaps, conflicts and omitted question parts.
5. **Follow up:** search specifically for unresolved requirements, at most the configured number of rounds.
6. **Answer or stop:** generate only when evidence passes the check. Existing output guards, citations, confidence
   assessment and quality escalation then run as configured.

The evidence checker runs **before** generation. The existing `confidence` feature evaluates the generated answer
**after** generation. Both can be enabled independently.

## Minimal configuration

Merge these sections into a working RAG YAML. `primary` and `judge` must be defined model aliases.

```yaml
planning:
  enabled: true
  model: primary
  max_requirements: 6
  max_queries: 3
  timezone: Asia/Kolkata

evidence_check:
  enabled: true
  model: judge

followup_retrieval:
  enabled: true
  max_rounds: 2
  max_queries_per_round: 2
```

`planning` and `evidence_check` require generation. Follow-up retrieval requires both evidence checking and document
retrieval. Planning replaces `live_data.auto_route`; configuration rejects enabling both routers at once.
The checker also works without a planner, treating the complete original question as one requirement.
Planning can work without a checker, in which case there is no pre-answer sufficiency gate.

Use `examples/intelligent.yaml` as a complete starting profile. Set its model endpoint environment variables locally.

```bash
pip install '.[llm]'
rag --config examples/intelligent.yaml validate
rag --config examples/intelligent.yaml init
rag --config examples/intelligent.yaml ingest examples/data/policy.md --scope examples/data/scope.json --document-id policy
rag --config examples/intelligent.yaml ask "How much annual leave is allowed, and who approves it?" --scope examples/data/scope.json
```

The same YAML works through `Rag.ask()` and the optional FastAPI `/ask` endpoint. No new API request fields are needed.

## Planner decisions

The planner can have its own model (`RAG_PLANNING_MODEL`), and question routes can limit it to difficult questions; see
[ROUTING.md](ROUTING.md). The model that writes the answer gets the requirements as a list of parts to answer.

The planner returns structured JSON containing:

- requirements that cover the user's question;
- document search queries;
- approved tool names and typed request parameters;
- an optional clarification question.

Tool parameters sourced from trusted scope are never offered to the planner. It cannot generate SQL, choose arbitrary
functions, change metadata filters, supply tenant identity, or create filesystem paths. Every selected tool and all
its arguments are validated before the first SQL call or document search. Duplicate tool calls are executed once.
An explicit SDK `tool_calls` argument remains authoritative, including `tool_calls=[]`: the planner cannot replace it.

Relative dates have a timezone-aware reference clock. Set `planning.timezone` to the deployment's business timezone
(default UTC). Non-UTC zones require the OS timezone database; on systems without it, install the standard `tzdata`
package. The planner is instructed to clarify ambiguous/missing identifiers instead of guessing. Type validation
cannot prove that a model selected the right business identifier; review on representative labelled questions.

## Evidence decisions

Requirements receive IDs such as R1 and R2. The checker must assess every ID exactly once and independently inspect
the original question for planner omissions. Each item has one of these states:

- `supported`: at least one existing evidence source is cited;
- `missing`: evidence does not establish the required fact;
- `conflict`: at least two cited sources disagree.

Unknown source IDs, incomplete coverage, malformed JSON and invalid follow-up targets fail closed. A conflict must
be resolved by the checker using supplied evidence before generation proceeds. This release does not add automatic
source-authority rules; configure and test the underlying corpus/source policies separately.

Missing user information returns `needs_clarification`. The clarification passes the configured output guards.
When optional sessions are disabled, the next call should include the original question and the user's
clarification, or your application can assemble that context explicitly.

## Follow-up searches and bounds

The checker can propose document queries for unresolved requirements or parts it noticed missing from the plan.
The package reuses the same retrieval strategy, reranker, metadata filters, tenant scope and parent expansion settings.
Duplicate queries are suppressed. Evidence is merged by chunk/parent identity; new targeted results receive context
space first. The checker sees exactly the context that will be sent to generation and reassesses after each round.
It can recover from an initial search with no results.

These follow-ups are separate from step-by-step planning, which can; see [ROUTING.md](ROUTING.md). Follow-ups do not execute new SQL tools or arbitrary calculations. Live calls are selected in the initial plan and
retain their fetch timestamps. A live-query failure stops the answer; document evidence is not substituted for it.

Hard bounds:

- Planner: up to `max_queries` document queries (1–5) and `max_requirements` requirements (1–8).
- Live calls: existing `live_data.max_tools`; duplicate calls do not run twice.
- Follow-up: `max_rounds` (1–2), each with up to `max_queries_per_round` (1–3) queries.
- All planner, checker, generation, guardrail, judge, retry and fallback calls share the existing request call/time budget.
- Existing retrieval recovery, if enabled, may rewrite/retry each individual search within its own configured bounds.

With defaults, the decision layer issues at most 3 initial searches plus 2 × 2 follow-up searches. A checker runs once
initially and after each completed follow-up round. No novel queries, no suggested queries, sufficient evidence or
exhausted limits stop the loop. Low answer confidence cannot bypass a failed evidence gate.

## Outcomes and traces

| Status | Meaning |
|---|---|
| `answered` | Evidence passed, and configured answer checks passed |
| `needs_clarification` | The caller needs to supply missing information |
| `invalid_plan` | The planner returned an invalid or unauthorized action plan |
| `not_assessed` | The evidence-check response was invalid, or a later answer quality check could not be completed |
| `insufficient_evidence` | Gaps/conflicts remain or no usable evidence was found |
| `cut_off` | The answer reached its length limit and `cut_off_answers` is `enforce` |
| `budget_exhausted` | Shared call/time limit stopped execution |
| `source_unavailable` | A required model or live data source failed |

Trace events include `question_plan`, `planned_tool`, `planned_search`, `evidence_check`, `followup_stopped` and
`evidence_stop`. Source IDs are local to a review round; final answer IDs refer to the final evidence list.
Trace coverage explains why the gate passed or failed; it is model judgement, not a correctness guarantee.

## Validation

Tests use scripted model decisions with real SQLite retrieval/live SQL. They verify actual control flow, filters,
SQL argument validation, no generation after failed checks, duplicate suppression, round/call limits, output guards,
API behavior and compatibility with existing quality escalation. Real-model decision quality remains a deployment
validation task. Use the existing integration model test with this profile via `RAG_TEST_MODEL_CONFIG` to exercise a
real endpoint, then evaluate multi-part and ambiguous questions from your own domain.
