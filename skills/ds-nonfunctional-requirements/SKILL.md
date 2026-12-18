---
name: ds-nonfunctional-requirements
description: Define measurable targets for performance, availability, recovery, security, privacy, cost and AI quality. Use alongside requirements, before design.
---

# Nonfunctional Requirements

Turn quality expectations into testable scenarios with explicit measurement contracts. Keep source targets as given, never invent missing ones, and never claim the system already meets them.

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Steps

1. **Set scope.** Read the reviewed SRS and requirements, `PROJECT_LOGIC.md`, architecture and any measurement evidence; record revisions and rule IDs. Name critical journeys, users, delivery stage, error costs, component boundaries, workload, constraints and the next activity. Never borrow another project's hardware, budgets or traffic.
2. **Classify each source statement**: qualitative expectation, supplied number, accepted objective, hard constraint, assumption or open decision. A supplied number may still lack measurement meaning or feasibility. Keep existing IDs and owners; a design preference is not a requirement. Ask at most three high-impact questions per round and keep specifying the rest.
3. **Pick quality scenarios** from [quality-scenarios.md](references/quality-scenarios.md): backend concerns for services and workers, DS/ML/GenAI only where present. Mark each area covered, open or not applicable. Each scenario: stimulus, source, environment and workload, affected journey, required response, response measure. Separate acknowledgment, durable acceptance, processing completion, external delivery and usable outcome. Cover overload, degraded dependency, startup, burst, stale data, invalid input, unauthorized, retry and concurrency, recovery and partial failure as relevant. Functional invariants stay linked to their FR or BR IDs; a 200 response is not a correct model answer.
4. **Write a measurement contract per NFR** after reading [measurement-and-verification.md](references/measurement-and-verification.md) (it lists the common measure pitfalls). Fields: ID, scenario, source; scope and workload (boundary, environment, input distributions, dependency and cache state, versions); measure (formula, units, start and end events, population, success rule, percentile, window, sample size); target (supplied value, proposals with rationale marked pending, exceptions, acceptance status, open decision IDs); verification (data source, method, conditions, evidence, insufficient-evidence rule); owner and state (accepted, proposed, unresolved, superseded; planned vs executed verification).
5. **Surface tradeoffs** among latency, throughput, memory, quality, cost, privacy and recovery. Never meet one target by quietly changing accepted retention, fallback, authorization, quality or error policy. Consequential targets go to the project owner; routine reversible measurement choices you make yourself.
6. **Plan verification**: representative workload, window, environment and versions, dependency conditions, positive, negative and degraded cases, observation method and completion criteria, plus what must be instrumented first. Keep specification completeness, feasibility and demonstrated compliance separate; one benchmark pass is not a general guarantee. Missing workload, window or sample support means "insufficient evidence", not pass. If measurement is unavailable, propose a focused experiment with an exit criterion.
7. **Persist and hand off.** Use [nonfunctional-baseline.md](assets/nonfunctional-baseline.md), compressed for small requests. When docs are in scope, update the project's quality document (or create `docs/NONFUNCTIONAL_REQUIREMENTS.md`) and link it from `PROJECT_LOGIC.md`, with proposals and open targets labeled and IDs kept. Give design, coding and testing the revisions, IDs, measurement contracts, accepted constraints, open questions and expected verification. State readiness for the named next activity only: ready, conditionally ready or blocked.

## Hand off

This skill specifies; it does not add instrumentation, run load, fault or security tests, train models, spend money, touch production or deploy. SLO operations, load tests, security verification and model evaluation are separate downstream skills. Never claim production readiness or stakeholder acceptance without evidence.

Usually next: [ds-system-architecture](../ds-system-architecture/SKILL.md), [ds-test-strategy](../ds-test-strategy/SKILL.md).
