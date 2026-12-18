---
name: ds-product-analytics-experimentation
description: Design trustworthy product metrics, event tracking and A/B experiments with valid analysis. Use for analytics or experiments.
---

# Product Analytics and Experimentation

Measure product behavior with versioned metric contracts and trustworthy events, and run experiments whose analysis is fixed before the results are seen.

Apply [the shared baseline](../_shared/BASELINE.md) first. Protect personal and confidential data.

## Steps

1. **Start from the decision.** Read [checks.md](references/checks.md). State the product decision, behavior or outcome, population, unit of analysis, owner and the action each result would trigger. Keep monitoring, analytics, causal experiments and business reporting apart.
2. **Write metric contracts**: numerator, denominator, entity and identity, eligibility, event-time vs processing-time rules, attribution window, dedup, late and missing data, bot, test and internal traffic, aggregation, segments; versioned and traced to product logic. A dashboard label is not a metric.
3. **Settle data rules before collecting**: inventory personal, device, tenant, prompt, model and sensitive data; purpose and legal basis, minimization, pseudonymization, access, retention, deletion, regional rules. An SDK-provided ID is not a reason to use it.
4. **Engineer events.** Names, producers, trigger semantics, fields, types, units, schema version, safe context, owners. Outcomes and money come from the authoritative server, not client events (which can be blocked, duplicated or forged). Validate at ingestion, count or quarantine invalid events, and monitor volume, uniqueness, missingness, duplicates, delay and version adoption. Test across variants, retries, offline queues, multiple tabs and devices, auth failures and long jobs; reconcile critical events with an independent source. ML: bind events to model, prompt, feature, index and data versions; keep delayed quality apart from engagement; watch feedback loops; clicks are not correctness.
5. **Design the experiment up front**: falsifiable hypothesis, primary metric, guardrails, minimum practical effect, assignment unit, population, randomization and stratification, variants, exposure rule, exclusions, allocation, power and sample size, duration, stopping rule; freeze the plan and version any deviation. Stable, mutually exclusive assignment; log assignment apart from exposure; analyze the accepted population (normally intention-to-treat) and never condition on post-treatment behavior. Address cross-device identity, clustering, network effects, carryover, novelty, seasonality and concurrent experiments.
6. **Validate before reading outcomes.** A/A or pre-launch checks when risk warrants; check balance and sample-ratio mismatch (diagnose it, never waive it), exposure parity, event loss, invariant metrics, contamination and config mismatch. A significant result from a broken experiment is not evidence.
7. **Analyze without result shopping.** Prespecified method; report population, sample, exposure, duration, effect size, interval and practical significance for primary and guardrail metrics; control error across metrics, variants and looks (valid sequential method if peeking). Subgroups are exploratory unless prespecified and powered, but adverse segments must not hide in an average. Record missing data, outliers, delayed outcomes and sensitivity checks; observational correlation is not a causal effect.
8. **Decide and record** ship, stop, iterate or collect more against the predeclared rule and all guardrails, with owner, tradeoffs and follow-up; keep negative and inconclusive results in an experiment registry. For model, retrieval or prompt changes, combine online evidence with offline quality, safety and latency gates.

## Hand off

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-observability-slos](../ds-observability-slos/SKILL.md), [ds-data-pipeline-reliability](../ds-data-pipeline-reliability/SKILL.md).
