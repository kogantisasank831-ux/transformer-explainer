---
name: ds-token-context-inference-cost-control
description: Cut LLM token, context and inference cost while keeping quality, using measured budgets and caching. Use when AI cost or latency is high.
---

# Token, Context, and Inference Cost Control

Lower the cost of AI features per successful outcome while keeping accepted quality, safety and latency. Token count alone is never the goal.

Apply [the shared baseline](../_shared/BASELINE.md) and [the AI baseline](../_shared/AI_BASELINE.md) first.

## Steps

1. **Set the economic and quality contract.** Read [checks.md](references/checks.md). Record outcome, request and workflow classes, tenant and priority, accepted quality, safety and latency, context needs, budget period, currency, price source and date, owner, and what happens on overage. Bind model, provider, runtime, tokenizer and template, prompt, tools, retrieval, cache, routing, generation settings, hardware and deployment, because tokenization and prices change.
2. **Draw the full cost boundary**: every token class the provider reports, cached reads and writes, embeddings, reranking, media units, retries, agent steps, vector storage, network and egress, CPU and GPU time and memory, idle capacity, observability and support. Keep estimated, metered, allocated, invoiced and realized cost apart.
3. **Instrument and reconcile.** Capture usage per physical call (requested vs resolved model, token classes, cache status, attempts, finish reason, latency, error) and roll it up to request, outcome and workflow with bounded-cardinality, content-free dimensions. Pinned-tokenizer estimates stay estimates. Reconcile traces with counters and billing exports for the same period and price version, including failed, cancelled and retried calls. Report cost per successful outcome and per accepted unit, token, call and retry distributions, cache reuse, idle vs busy cost and high-percentile spend, by workflow, model, tenant, feature, version and failure class; averages hide runaway requests.
4. **Allocate context deliberately.** Keep an envelope below the model limit with reserved output and a safety margin; budget instructions, user input, authoritative state, retrieved evidence, tool results, history and examples, with priority and truncation rules. When required evidence will not fit, reject, paginate, retrieve, clarify or go asynchronous. Count tokens after the real chat template; bound documents, tool outputs, images and schemas; deduplicate and keep source IDs through compression. Summaries of history must keep decisions, prohibitions, identifiers, units, blockers and provenance, be versioned and tested at boundary lengths and over repeated cycles. Set output limits from the task contract (truncated JSON is not a saving) and stream only where cancelling actually stops billing.
5. **Reduce work without hiding cost** using [levers.md](references/levers.md): caching, semantic caching, routing, batching, self-hosted efficiency and waste removal.
6. **Enforce budgets.** Preflight and runtime limits on requests, tokens, model calls, tool calls, time and estimated cost per workflow and tenant; reservation plus reconciliation where concurrent overspend matters. Define warn, degrade, queue, ask-the-user, stop and exception behavior; quotas are atomic and fair, and failures return typed actionable state, never a silent partial answer.
7. **Prove the saving.** Evaluate exact candidates on a quality-cost set (normal, long-context, multilingual, high-value, ambiguous, adversarial and failure cases) for correctness, groundedness, safety, structured validity, user outcome, latency and total cost; show the Pareto frontier and hold every important slice to its guardrail. After rollout, compare realized savings with a comparable demand and quality baseline (price, traffic mix, retries, cache warm-up, commitments, displaced costs). Monitor unit cost, distributions, cache, route mix, budget exhaustion and delayed quality; roll back when a gate is crossed, and revisit when models, prices, limits or traffic change.

## Hand off

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-prompt-structured-output-engineering](../ds-prompt-structured-output-engineering/SKILL.md), [ds-model-serving-inference-optimization](../ds-model-serving-inference-optimization/SKILL.md).
