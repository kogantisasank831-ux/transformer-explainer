---
name: ds-srs-gap-analysis-business-process-validation
description: Audit an SRS and its business processes for gaps, conflicts and unanswered rules before coding (gate G1). Use when an SRS or spec exists.
---

# SRS Gap Analysis and Business Process Validation

Audit an SRS and its business processes until each slice has an accepted, testable baseline, or a clear list of what blocks it. The audit prepares the base for coding; it does not implement or approve the product.

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal, confidential, licensed and model-sensitive information in examples, reports and version control.

## Steps

1. **Set the baseline.** Read [checks.md](references/checks.md). Record target component, SRS title, revision, date and status, linked change requests, diagrams, policies, contracts, data dictionaries, prototypes, tickets, the existing `PROJECT_LOGIC.md` and `WORK_PROGRESS.md`. Record document owners, decision makers, technical owners and which source wins on conflict. Never merge conflicting revisions silently.
2. **Name what the audit must unblock** (architecture, API or data design, estimates, implementation, testing, migration, release, operations) and the rule for blocking, nonblocking and deferred gaps. Give stable IDs to requirements, rules, processes, steps, states, entities, interfaces, acceptance criteria, questions and decisions; tag each statement as stated, observed, inferred, proposed, answered, accepted or superseded.
3. **Test requirement quality.** Each requirement: one obligation, clear actor and trigger, bounded conditions, verifiable, traceable, with a priority and acceptance source. Split compound ones and keep the parent link. Challenge vague words (fast, normal, real time, sufficient) where they affect implementation. Build a glossary; catch synonyms, homonyms, undefined acronyms and mismatched units, currencies, time zones, rounding and identifiers. Record contradictions across prose, tables, diagrams, examples, schemas and prototypes; an example illustrates, it does not define the whole rule. Find orphan requirements, objectives without requirements and requirements without an acceptance path. An ID and a sentence do not make a requirement complete.
4. **Reconstruct every end-to-end process** with [process-checklist.md](references/process-checklist.md): process fields, happy, alternate and exception paths, a state-transition table per consequential entity, system and human handoffs, data lifecycle and authority, cross-cutting and conditional ML/GenAI requirements. A happy path without failure and recovery behavior is not an implementation baseline.
5. **Keep a question and conflict register**, one decision per question, with the fields and query families in the checklist. Mark assumptions with source, impact and expiry; an implementer default is a proposal until accepted. Record conflicts without picking the newest, easiest or current-code behavior unless the authorized owner decides.
6. **Validate with scenarios and walkthroughs.** Turn key rules into concrete examples (given state and input, actor and action, expected state, output, effect and failure), including boundaries, negatives, duplicates, concurrency and recovery; use decision tables for interacting conditions. Walk the process with business, operations, data, security and engineering owners; reconcile differences in the register. Attendance is not acceptance: record who answered, who had authority, the exact accepted wording and date. Keep the table behind any diagram; a polished BPMN diagram can still miss a decision.
7. **Classify coding readiness per process slice.** A slice is ready when actors and authority, rules, states, data and contracts, failure and recovery, NFRs and acceptance oracles are accepted or explicitly waived by the authorized owner. Schedule pressure never turns an open question into a default.
8. **Record `G1_SRS_LOGIC`** in the target `PROJECT_LOGIC.md` gate table: `PASS` only when every material area and critical question is resolved for the named scope; `CONDITIONAL` only with each permitted independent slice listed and blockers that cannot affect it; otherwise `BLOCKED` (never `NOT_APPLICABLE`). Include SRS and logic revisions, coverage evidence, open Q-IDs, affected slices, owner and next gate. Missing or blocked G1 stops domain coding for that slice only.
9. **Persist each accepted answer the same day.** In `PROJECT_LOGIC.md`: revision, decision ID, exact effective rule, decision maker, acceptance evidence and date, affected IDs, implementation status, intended verification, and a change-impact note; mark prior logic superseded and log the rationale with `skills/tools/log_decision.py`. An answer is not acceptance; keep proposed, answered, accepted, rejected, waived and superseded distinct. Store current effective behavior, not the whole discussion.
10. **Report** a coverage matrix from objective through requirement, rule, process, state and interface to acceptance evidence and planned code and tests, plus ready slices, blockers, conflicts, assumptions, waivers, owners and next review. While active, keep resume state in `WORK_PROGRESS.md`; on completion, move durable facts into project logic.

## Hand off

Never claim SRS completeness, process validity or coding readiness from a document review, a meeting, a question list or a passing syntax check alone. Python behavior later built from this baseline needs `pytest` tests tied to the accepted rule IDs.

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-nonfunctional-requirements](../ds-nonfunctional-requirements/SKILL.md), [ds-system-architecture](../ds-system-architecture/SKILL.md).
