# Process, state and question checklist

Read during steps 3–5 of the SKILL.md.

## Per process, capture

Name and purpose; initiating event and actor; scope and channel; preconditions; authoritative inputs and system of record; ordered activities and owners; decisions with complete branch conditions; rules and calculations; state transitions; data created, read, updated, deleted; integrations and messages; outputs; postconditions; audit evidence; notifications; timing; completion definition.

## Paths to walk

Happy path, every stated alternate path, and realistic exceptions: invalid, missing, duplicate, late, stale, conflicting or unauthorized input; dependency timeout or outage; partial completion; retry; cancellation; expiry; rejection; manual correction; escalation; compensation; rollback; reopen. For each: who can act, when, on which object, with what idempotency and what visible result. Model scheduled, batch and asynchronous work, not only screens.

## State-transition table per consequential entity

Initial and terminal states, actor and guard per transition, side effect, event, retry or reversal, concurrency rule, audit record. Look for unreachable states, transitions with no rule, terminal states that can still change, orphaned in-progress states, conflicting simultaneous actions.

## Handoffs

System: producer and consumer, contract, identity and authorization, ordering, duplicates, acknowledgement, timeout, retry and dead letter, reconciliation, versioning, ownership. Human: queue, assignment, absence and delegation, service time, escalation, evidence. A notification does not prove the next step happened.

## Data, authority and cross-cutting

Data source, purpose, validation, ownership, visibility, edit rights, history, retention, deletion, legal hold, exports, audit, report definitions; calculations traced to inputs, units, rounding, cutoffs, corrections. Authentication, authorization, tenant isolation, segregation of duties and approval thresholds checked independently of the UI. Cross-cutting: workload, performance, availability, recovery, privacy, security, accessibility, compatibility, observability, support, cost, deployment, migration, decommissioning. DS/ML/GenAI only where present: data and label provenance, leakage-safe evaluation, model/prompt/index identity, quality and safety gates, abstention, human oversight, drift and feedback, fallback, retraining authority.

## Question register fields

Stable ID; exact neutral question (no embedded preferred answer; never "what happens on error?" but the specific failure, state, actor and decision); evidence gap or contradiction; why it matters; affected IDs; implementation and test impact; options marked as proposals; blocking stage and severity; answer owner and decision authority; due date; status; answer source; acceptance evidence; follow-ups. One decision per question; group for stakeholder efficiency.

Query families: objective, scope, terms, actors, authority · trigger, sequence, branching, calculations, state, completion · exceptions, cancellation, timeout, retry, compensation, rollback, manual recovery · data source, validation, ownership, history, retention, privacy, reporting, audit · contracts, identity, ordering, versioning, partial failure, reconciliation · workload, performance, availability, recovery, security, accessibility, observability, cost, support · acceptance examples, test oracle, release, migration, monitoring, fallback, ownership · conditional ML/GenAI data, evaluation, safety, oversight, lifecycle.
