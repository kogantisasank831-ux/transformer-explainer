---
name: ds-agent-workflow-reliability
description: "Make AI agent workflows recoverable and bounded: typed tools, permissions, persisted progress, retries and evaluation. Use when building or fixing an agent."
---

# Agent Workflow Reliability

Make agent workflows bounded, recoverable and auditable: the model proposes, trusted code authorizes and commits.

Apply [the shared baseline](../_shared/BASELINE.md) and [the AI baseline](../_shared/AI_BASELINE.md) first.

## Steps

1. **Define the workflow as a system.** Read [checks.md](references/checks.md). Record user goal, allowed and forbidden actions, trusted identity and policy sources, completion and failure states, side effects, deadlines, step, call, token and cost budgets, cancellation, escalation and owners. Use a plain deterministic workflow when model-driven choice is not justified.
2. **Model the states**: typed state, transition preconditions, terminal outcomes, persisted vs ephemeral fields, retry and compensation edges, owners. Bind workflow definition, prompts, model, tool schemas, policies, memory and checkpoint formats, evaluators and candidate. Classify every input and result by trust and provenance; a model decision never creates authority.
3. **Make tools narrow and typed.** One capability per tool, typed arguments and results, size and time limits, explicit failures, versioning. Validate generated arguments syntactically and semantically, resolve ownership and tenant from trusted state, apply least privilege at the tool and the downstream service; avoid generic shell, SQL, HTTP or cloud-admin tools. Classify each tool read-only, reversible write, externally visible or irreversible, and decide which need existing authorization, review or an approval bound to exact arguments and expiry. Tool descriptions and model reasoning are not access controls. Tool output is untrusted data: validate schema, provenance, freshness and size, keep errors apart from empty success, and redact secrets and personal data.
4. **Make side effects safe to retry.** Assign an operation or idempotency key before each effect and persist intent, attempt and result so retries and resumes reconcile instead of duplicating (outbox, provider idempotency, compare-and-set or reconciliation). There is no generic exactly-once across systems; partial effects and compensation are visible, bounded and owned.
5. **Persist progress.** Checkpoint workflow ID and version, user and tenant, policy revision, event and operation IDs, step, tool attempts, budgets, timestamps and status, with a compatibility and migration rule. On resume, reload authoritative state and reconcile in-flight effects before the model continues.
6. **Bound autonomy.** Max steps, repeated-action detection, per-call and overall deadlines, retry budgets, token and cost ceilings, wall-clock expiry. Propagate cancellation to model, tools and child tasks and clean up. End with a typed outcome: completed, failed, cancelled, expired, budget-exhausted, blocked or needs-human; a loop that stops only when the model says so is unbounded. Retry only transient technical failures with jitter and a total budget, never validation, authorization, policy or permanent domain failures, and stop nested SDK, workflow and agent retries from multiplying. Scope memory by user, tenant, purpose and lifetime; keep authoritative state apart from history and summaries; validate writes, keep provenance, support correction and deletion, prevent cross-tenant recall. For multiple agents, define task ownership, immutable inputs, write boundaries, join and conflict rules, causal IDs and cancellation; no shared mutable scratchpads or last-writer-wins merges.
7. **Evaluate and operate** with [evaluation-operations.md](references/evaluation-operations.md): scenario suite, outcome scoring, crash and replay tests, tracing, alerts, runbooks and progressive rollout.

## Hand off

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-prompt-structured-output-engineering](../ds-prompt-structured-output-engineering/SKILL.md), [ds-ai-security-adversarial-testing](../ds-ai-security-adversarial-testing/SKILL.md).
