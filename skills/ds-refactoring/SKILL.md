---
name: ds-refactoring
description: Restructure backend and data science code while preserving its accepted observable behavior and supported contracts. Use to extract notebook logic, remove duplication, simplify modules, isolate effects or improve testability in an existing implementation. Establish characterization and compatibility evidence, keep behavior fixes explicit, and avoid speculative rewrites, silent model/data changes, broad modernization or deployment.
---

# Refactoring

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Use existing accepted contracts for small well-specified changes without demanding a new SRS.

## Establish what must remain equivalent

1. Identify the concrete structural problem and bounded outcome. Map consumers, public and relied-upon internal interfaces, persistence/artifact formats, effects and operational constraints. Distinguish accepted intent, current quirks and known defects; do not label every current bug an accepted business rule.
2. Define an observable preservation contract: successful outputs, validation/errors, defaults, ordering, mutation, transactions and side-effect counts, timing/resource requirements where contractual, supported imports/serialization, and applicable data/model semantics. Capture baseline results from representative fixtures. Use characterization tests where behavior is unclear; name those as observations rather than approvals.
3. Read [preservation-checks.md](references/preservation-checks.md). Establish behavior-level checks before risky moves. If an unrelated existing test fails, record the baseline and keep its status visible. Separate an intentional behavior correction from structural work in the plan/diff; do not silently fix business semantics while claiming equivalence.
4. Refactor in small coherent steps. Reuse established APIs, isolate pure logic from I/O, preserve dependency and execution order, and retain a compatibility wrapper when consumers need one. Avoid new abstractions/dependencies without a concrete reduction in complexity. Preserve supported runtimes and artifact schemas.
5. Compare old and new paths on agreed fixtures using explicit equality/tolerance rules and side-effect traces where appropriate. Include failure/cleanup behavior and relevant concurrency outcomes. Do not approve a new numerical tolerance, changed prediction threshold or reordered output simply because the rewritten implementation differs.
6. Remove temporary duplicated paths only after consumer/equivalence evidence supports removal. Document migration, rollback and remaining constraints when public boundaries or persistent state are involved. A speed or memory improvement is a hypothesis until measured with a comparable workload.

Use [refactoring-record.md](assets/refactoring-record.md) for the baseline, structural steps and evidence. Keep changes to product rules in the accepted decision process; update code/test links even when semantics are unchanged. If baseline behavior cannot safely be reproduced, state the limited evidence and use the smallest defensible change.

## Hand off

Use behavior-based cases and failure paths, not assertions that mirror private implementation.

Do not claim production readiness, performance or release approval from static inspection.

Record the result in [the record template](assets/refactoring-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
