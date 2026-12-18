---
name: ds-code-review
description: Review a bounded diff or pull request for backend and data science products against accepted rules, contracts and repository conventions. Use before merging a feature, fix or productionization change to identify actionable correctness, security, data/ML validity and regression risks with file-level evidence. Keep review-only work read-only; do not replace it with a repository audit, implementation, deployment or generic style checklist.
---

# Code Review

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Use existing accepted contracts for small well-specified changes without demanding a new SRS.

## Review the change in context

1. Establish the exact base and head revisions and requested review scope. Read the complete diff, relevant unchanged callers/callees, contracts, migrations, tests and CI configuration. If the base/head or intent is missing, state the scope limitation; do not claim complete PR coverage.
2. Trace consequential paths from input/authority to state, output and failure. Compare accepted rules to before/after behavior. Inspect migrations and rolling compatibility, transaction/retry semantics, sensitive-data handling and resource use. Apply the relevant backend or DS surfaces in [review-checks.md](references/review-checks.md).
3. Challenge verification: does a test actually fail for the defect, assert observable behavior and cover relevant failure/boundary cases? Distinguish mocked unit coverage from real integration and candidate-matched CI. Run bounded existing checks when the review environment supports them; never execute untrusted hooks or real-service effects merely to review a diff.
4. Report actionable findings, prioritizing concrete regressions or material pre-existing problems within the requested scope. Give a small changed location when applicable, trigger/preconditions, observed mechanism, user/data impact, rule/contract evidence, confidence and proportionate remedy. Label severity by impact and likelihood; do not inflate style preferences into blockers or assert a conjectured exploit/incident as observed fact.
5. Deduplicate findings by root mechanism. Separate evidence-backed findings, questions that could change correctness, optional maintainability suggestions and validation limitations. Avoid speculative laundry lists, invented requirements or generic praise. If no actionable findings are supported, say so and state residual gaps; that does not prove safety.

Use [code-review.md](assets/code-review.md) when a structured report is useful. A review request authorizes inspection and safe verification, not code edits, PR submission, merge or deployment. If fixes are explicitly requested, implement the authorized scope with the coding/refactoring workflow and verify separately. Do not rewrite project acceptance to excuse a defect.

## Hand off

Use behavior-based cases and failure paths, not assertions that mirror private implementation.

Do not claim production readiness, performance or release approval from static inspection.

Record the result in [the record template](assets/code-review.md) plus the [shared handoff fields](../_shared/RECORD.md).
