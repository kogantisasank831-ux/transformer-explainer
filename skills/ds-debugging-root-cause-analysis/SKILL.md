---
name: ds-debugging-root-cause-analysis
description: Diagnose backend and data science defects, regressions, flaky behavior or incorrect results using reproducible evidence and controlled hypotheses. Use when investigating exceptions, API/worker failures, data/model discrepancies or reported performance regressions, and implement a scoped fix when requested. Separate symptoms, contributing factors and proven causes; do not substitute for live incident command, broad security testing, load benchmarking or deployment.
---

# Debugging and Root Cause Analysis

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Use existing accepted contracts for small well-specified changes without demanding a new SRS.

## Build and test a causal explanation

1. Capture expected versus actual behavior, affected inputs/tenants/time window, severity, first known good/bad revisions and environment/runtime/dependency/config/data/model identities. Collect minimal sanitized logs/traces and reproducible fixtures; do not expose secrets or assume a report establishes the cause.
2. Reproduce in an isolated appropriate environment. State whether the symptom is reproduced, historical-only or still unconfirmed. Minimize the case while preserving relevant boundary/effect/interleaving. Record baseline checks before changing code. Avoid retrying real side effects, replaying production traffic or mutating production data to investigate.
3. Trace the full path across input validation, authority, transformations, persistence, background work and external systems. Read [diagnostic-checks.md](references/diagnostic-checks.md). Maintain a small hypothesis ledger: proposed mechanism, supporting/contrary evidence, discriminating experiment and result. Prefer high-information controlled checks over simultaneous speculative edits.
4. Change one causal variable at a time where practical. Pin the relevant environment/data/config, inject clocks/randomness/dependencies, compare known-good and bad paths or bisect safe revisions. Separate environmental drift, invalid assumptions, data issues and code defects. A correlation, passing retry or successful mitigation does not by itself prove root cause.
5. Establish a supported causal chain from trigger to mechanism to symptom, including contributing factors and remaining uncertainty. If evidence is insufficient, report the most likely hypothesis with confidence and the next discriminating check; never fabricate a conclusive cause or new incident timeline.
6. If fixing is authorized, implement the smallest correct change consistent with accepted rules. Add a regression that exhibits the defect before the fix when feasible, then run it and affected checks after. Verify alternate/failure paths to avoid moving the defect. Keep mitigation, permanent correction and prevention separate. If only diagnosis was requested, provide the bounded remedy without editing code.

Use [root-cause-record.md](assets/root-cause-record.md) for substantial investigations. Route unresolved product expectations through the logic/decision ledger; do not rewrite expected results to match the defect. Handle urgent live remediation through the project's incident process and actual authorization; this workflow alone is not deployment authority.

## Hand off

Use behavior-based cases and failure paths, not assertions that mirror private implementation.

Do not claim production readiness, performance or release approval from static inspection.

Record the result in [the record template](assets/root-cause-record.md) plus the [shared handoff fields](../_shared/RECORD.md).
