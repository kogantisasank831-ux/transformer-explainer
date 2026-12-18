---
name: ds-agent-workflow-reliability
description: Design, implement, and evaluate reliable AI agent workflows embedded in production backends and data science systems. Use for explicit state machines, model and deterministic control boundaries, typed tools, authorization and least privilege, side-effect idempotency, checkpoints and resume, retries and compensation, step time and cost budgets, loops and termination, cancellation, human decisions, memory lifecycle, concurrency and multi-agent handoffs, trajectory and outcome evaluation, replay, observability, release gates, and incident recovery.
---

# Agent Workflow Reliability

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep the ordinary backend around the AI component production-grade: typed contracts, authorization, idempotency, bounded concurrency, errors, cleanup, observability, and recovery still apply. Use AI-specific controls only where an AI component exists.

Never let generated text grant permissions, change accepted policy, or override trusted instructions. Protect personal, confidential, licensed, prompt-sensitive, and model-sensitive data throughout prompts, logs, caches, traces, fixtures, and reports.

## Define the workflow as a system

1. Read [the agent reliability checks](references/checks.md). Define the user goal, supported and forbidden actions, trusted identity and policy sources, completion and failure states, side effects, deadlines, step/call/token/cost budgets, cancellation, escalation and accountable owners. Use an ordinary deterministic workflow when model-driven choice is not justified.
2. Draw the state machine or graph with typed state, transition preconditions, terminal outcomes, persisted versus ephemeral fields, retry and compensation edges, and ownership. Bind workflow definition, prompts, model/runtime, tool schemas/versions, policies, memory and checkpoint formats, evaluator set and deployable candidate.
3. Classify each input and result by trust and provenance. The model proposes text, plans or tool calls within its contract; trusted code authenticates, authorizes, validates and commits effects. A model decision cannot create authority.

## Make tools narrow, typed and effect-aware

Give each tool one clear capability with typed arguments and results, size/time limits, explicit ordinary failures and stable versioning. Validate generated arguments against syntax and semantic constraints, resolve object and tenant ownership from trusted state, and apply least privilege at the tool and downstream service. Avoid generic shell, database, HTTP or cloud-admin tools when a bounded domain operation is sufficient.

Classify tools as read-only, reversible write, externally visible or irreversible. Define which actions require existing user authorization, additional review or an approval checkpoint under product policy. Bind approvals to exact arguments and expiry; do not reuse a vague approval after the plan changes. Tool descriptions and model reasoning are not authorization controls.

Assign an operation/idempotency key before every side effect. Persist intent, attempt and result so retries or resumes reconcile rather than duplicate. Use transactional outbox, provider idempotency, compare-and-set or domain reconciliation as appropriate. There is no generic exactly-once guarantee across independent systems. Make partial effects and compensation visible, bounded and owned.

Treat tool output as untrusted data. Validate result schemas, provenance, freshness and size; keep errors distinct from empty success. Do not feed unlimited logs or hostile web content back as instructions. Redact secrets and personal data before model context or telemetry.

## Persist progress and bound autonomy

Persist state at safe checkpoints with workflow ID, version, user/tenant, accepted policy revision, event/operation IDs, step, tool attempts/results, budgets, timestamps and terminal status. Define checkpoint compatibility and migration. On resume, reload authoritative state and reconcile in-flight effects before asking the model to continue.

Set maximum steps, repeated-action detection, per-call and overall deadlines, retry budgets, token/cost ceilings and wall-clock expiry. Propagate cancellation to model, tools and child tasks, then clean up owned resources. Terminate with typed completed, failed, cancelled, expired, budget-exhausted, blocked or needs-human outcomes. A loop that stops only when the model says it is done is unbounded.

Retry transient technical failures with jitter and a total budget; do not retry validation, authorization, policy, insufficient-evidence or permanent domain failures as if they were transient. Preserve attempt-level evidence. Prevent nested SDK, workflow and agent retries from multiplying calls.

Scope memory by user, tenant, purpose and lifetime. Distinguish current authoritative state from conversation history, model summaries and long-term memory. Validate writes, retain provenance, support correction/deletion and prevent cross-tenant recall. A generated summary can omit or distort constraints and must not silently replace accepted project logic.

For parallel or multi-agent work, assign task ownership, immutable inputs, write boundaries, join and conflict rules, causal IDs and cancellation. Validate handoff schemas and provenance. Shared mutable scratchpads, duplicate tool authority and last-writer-wins merges create hidden races; use an explicit coordinator or conflict resolution policy.

## Evaluate recovery and release behavior

Build scenario suites from accepted journeys and failures: malformed or adversarial input, ambiguous goal, tool timeout/unavailability, partial side effect, crash before/after commit, duplicate delivery, stale checkpoint, approval denial/expiry, cancellation, budget exhaustion, repeated loop, conflicting agents and memory isolation. Use synthetic identities and sandboxed dependencies for destructive paths.

Score terminal outcome and externally committed state independently of the trajectory. Also inspect tool selection/arguments, policy violations, evidence use, unnecessary calls, loop/retry amplification, latency and cost. Do not require one exact reasoning trace when several safe trajectories are valid. Calibrate model judges and use deterministic state assertions for permissions and side effects.

Test crash/restart and replay. Replay model/tool observations for diagnosis, but never blindly replay writes; reconcile by operation ID and current authoritative state. Run repeated trials for stochastic branches and report distributions and failure categories rather than the best run.

Trace one workflow across model calls, tool attempts and backend effects with workflow/step/operation IDs, exact versions, status, latency and token/cost measures. Apply sampling and privacy controls to content. Alert on stuck workflows, budget/loop exhaustion, repeated tool errors, reconciliation debt and policy violations. Provide runbooks to pause intake, cancel safely, resume/reconcile, disable a tool/model route and recover partial work. Roll out the exact workflow bundle progressively with rapid disablement.

## Hand off

Never claim prompt correctness, RAG quality, agent reliability, adversarial resistance, or cost control from schema validity, a demo, one trace, one attack string, an aggregate score, or an estimate alone.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).
