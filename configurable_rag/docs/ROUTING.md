# Question routes and the planner

Two separate options. Both are off by default, and each can have its own AI model.

| Option | What it does | Good for |
|---|---|---|
| Question routing | Sends each question down one route, and only the sources of that route are used | Projects where questions differ: a status, a policy, a general term |
| Planning | Splits a question into parts and chooses where to look for each, before the answer is written | Difficult questions that need several searches or queries |

```yaml
# config/quality.yaml
question_routing_enabled: true
router_model: openai/a-small-fast-model      # empty: the AI model

planning_enabled: true
planning_model: openai/a-strong-model        # empty: the AI model
```

Their keys and addresses are `RAG_ROUTER_KEY`, `RAG_PLANNING_KEY`, `router_url` and `planning_url`.

With both on, only routes with `plan: true` use the planner, so simple questions stay fast. With planning alone, every
question is planned.

## The routes

These four are there from the start. They are in `config/routes.yaml`, where you can change them, delete them or add
your own.

| Route | Example | Answers from | AI calls |
|---|---|---|---|
| `live_data` | What is the status of RFQ-118? | SQL only | 2 |
| `documents` | What does our travel policy say about hotels? | Document search and the files in `context` | 2 |
| `general_knowledge` | What is a PO? | What the AI model knows | 2 |
| `complex` | Which open RFQs ask for something that our contract does not cover? | Everything, after planning | 3 |

The calls are those for routing, planning and answering. Chat, guardrails, checks and AI-written SQL add their own.

A route of your own:

```yaml
routes:
  rfq_status:
    description: The status, owner or deadline of one RFQ
    examples: ["Is RFQ-118 still open?"]
    use: [sql]
    queries: [rfq_status]
```

| Field | Meaning |
|---|---|
| `description` | When to choose this route. The AI reads it, so this matters most |
| `examples` | A few questions of this kind |
| `use` | `sql`, `documents`, `files`, or several. `model` alone is the AI model's own knowledge |
| `queries` | Only these queries of `config/queries.yaml`, or `write_sql` for SQL that the AI writes. Empty: all |
| `plan` | `true` lets the planner prepare the steps, with the sources of this route |
| `note` | A sentence under every answer of this route |

A source that is switched off is left out of the routes, and a route without sources is not offered. A route with `plan`
is not offered while planning is off.

Try your descriptions before you use them. Nothing is searched or queried:

```bash
rag route "What is the status of RFQ-118?"
```

## What happens to a question

1. The access check and the guardrails for the question come first, on every route.
2. The router picks a route and, for SQL, the query and its values, in one AI call. If a value is missing, it asks.
3. Only the sources of that route are used. A later search for missing evidence stays inside the route as well.
4. If no route fits, or the choice cannot be used, the question may use every source, as without routing.

A caller that sends its own `tool_calls` has already chosen, so its question is not routed.

## Step by step

"What warranty terms apply to the product in RFQ-118?" needs two linked lookups: SQL finds the product, and only then can the
documents be searched for its warranty. For such questions, switch on:

```yaml
# config/quality.yaml
planning_enabled: true
planning_steps_enabled: true
planning_max_steps: 3        # 2 to 6, the first step included
```

After each step the planner reads what was found and plans the next one with those values. It stops when nothing is
missing, when it only repeats itself, or at the limit. Then the answer is written from the results of all steps.

- Each step after the first costs one more call to the planner, so these answers are slower. All steps share
  `max_model_calls` and `request_seconds` in `config/model.yaml`. A question that finds everything at once also needs one
  extra call, to see that nothing is missing.
- With routing on, only routes with `plan: true` have steps, and every step stays inside the route.
- Every step has the same access checks and guardrails as the first. The planner sees results after personal data is
  hidden, so it cannot search for a hidden value. A lookup for a record that the person may not see is left out.
- If the planner returns something unusable after the first step, the answer is written from what was found so far.
- `next_step` in the audit trail shows each step.

## Answers from what the AI model knows

Such an answer has no sources that anyone can check, so it is marked:

- `basis` is `model_knowledge`, and `sources` is empty. Every other answer has `basis: sources`. Show the difference in
  your application.
- The `note` of the route stands under the answer. JSON answers have no note; use `basis`.
- `route` names the route, also in the audit trail.

The model is told not to guess about a particular record, person, amount or internal rule. It then hands the question
back, and the package looks in your sources. An answer that names an invented source is refused.

The answer check and the evidence check need sources, so they do not run on this route. The guardrails do. To keep people
from asking about anything at all, switch on the topic check in `config/guardrails.yaml`, or delete the route.

## What to know

- The AI can pick the wrong route. A question sent only to SQL does not look in the documents; if the data does not hold the
  answer, the reply says so. Better descriptions and examples help most.
- Without step-by-step lookup, the planner decides everything at once, and a lookup cannot use the result of another one.
- `routing_enabled` in `config/model.yaml` is something else: it shares calls between several servers of one model.

In `rag.yaml` the sections are `question_routing` (`enabled`, `model`, `routes`) and `planning`, with
`planning.step_by_step` (`enabled`, `max_steps`).
