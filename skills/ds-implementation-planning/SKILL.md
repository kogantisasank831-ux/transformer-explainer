---
name: ds-implementation-planning
description: Turn accepted requirements and design into dependency-ordered slices with rule traceability and test plans (gate G3). Use before coding a feature.
---

# Implementation Planning

Produce a plan a coding session can execute and verify without guessing business intent, with evidence, decisions, assumptions and status kept explicit.

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Steps

1. **Check the baseline.** Verify any recorded branch and commit and tell a resumable item from stale or finished work. Name the outcome, existing behavior, constraints and dependencies; keep current code boundaries and test tools (no rewrite for style). Use current logic and linked sources; never infer authorization, retention, expiry, fallback or numeric targets.
2. **Check the gates.** Under the lifecycle, `G1_SRS_LOGIC` and `G2_ARCHITECTURE_CONTRACTS` must pass or explicitly permit the named slice. You may sequence blocked work, but a slice is not coding-ready while either is missing, blocked or conditional for another slice.
3. **Cut slices** after reading [planning-checks.md](references/planning-checks.md): bounded, reviewable slices that each deliver observable behavior. Each task has a stable ID, rule, requirement and contract IDs, preconditions, files or modules, inputs and outputs, acceptance evidence, test cases and owner (or unassigned), in an explicit dependency order without cycles.
4. **Front-load risk.** Put discovery and feasibility first (data access and labels, inference fit, provider contracts, migration integrity, ambiguous external effects) with exit criteria and no fabricated results. Mark tasks blocked by specific question IDs and those that can proceed. Include contract evolution, version coexistence, backfills and cutover, idempotency, concurrency, recovery and compatibility where relevant; not every migration is reversible. DS: data contracts, leakage-safe evaluation, baselines, artifact lineage, inference parity, quality and rollback evidence. RAG and agents: permissions, grounding, tool and state boundaries, budgets, failure and replay. No ML infrastructure for ordinary backends. Note shared migrations and integration points before calling tasks parallel; do not launch agents or run the plan.
5. **Plan verification and release with the work.** Behavior-changing tasks get success, boundary and error, permission, duplicate and race, and recovery checks, reusing existing tests. Plan local checks, the mandatory CI pytest unit and integration gate per Python candidate, safe staging smoke before promotion and post-deploy verification; deep, load and destructive checks only in isolated environments. Tie model, data and prompt quality gates to releases; unit tests do not replace quality, capacity or restore evidence. Add packaging, config, ownership, observability, cutover, rollback and docs tasks at the right depth.
6. **Deliver** with [implementation-plan.md](assets/implementation-plan.md): dependency order, task register, critical risks and decisions, verification and release sequence, independent work, and a definition of done per slice. Estimates only when asked, with assumptions; no invented deadlines, staffing or acceptance. Keep planned, active, implemented, parked, verified and blocked distinct; a planned test is never "passed".
7. **Record `G3_PLAN_TEST_STRATEGY`** in the gate table with scope, plan and test-strategy revisions, dependencies, suites and release gates, blockers, owner and next gate: `PASS` only when the slice can be built and verified without guessing, `CONDITIONAL` only for listed independent slices, otherwise `BLOCKED` (never `NOT_APPLICABLE`).
8. **Set up the resume point.** Link the plan from `PROJECT_LOGIC.md` and update stable capability status there. Create or refresh `WORK_PROGRESS.md` for the active slice: objective, logic revision and IDs, branch, commit and dirty state, inputs and outputs being changed, blockers, last verified checkpoint, current gate and the exact next action. Give the coding session the logic, design, contract and NFR revisions, task and rule IDs, code locations and test expectations. When the baseline changes, remap affected tasks and keep superseded ones visible.

## Hand off

State readiness for the named next activity with scoped blockers. This skill does not write code, install tools, run experiments or deploy. Record with the plan template plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-test-strategy](../ds-test-strategy/SKILL.md), [ds-project-setup](../ds-project-setup/SKILL.md).
