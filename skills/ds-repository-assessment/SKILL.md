---
name: ds-repository-assessment
description: Map an existing codebase, compare it with accepted logic and list evidence-backed gaps by priority. Use first on any existing repo.
---

# Repository Assessment

Establish what exists, what is documented, what is verified and what is unknown before proposing changes. The output is an evidence-backed assessment, not a rewrite or a production certification.

Apply [the shared baseline](../_shared/BASELINE.md) first.

## Steps

1. **Bound it.** Name the repository or component, the user's objective, access and the next activity. In a monorepo, assess applications and shared libraries separately. Record commit or snapshot, dirty state, date and runtime constraints; never discard or stage the user's edits. When resuming, verify the recorded branch and commit first. Scale depth to the task; ask only if the component or goal cannot be inferred.
2. **Inventory without dumping.** Use `rg --files`, manifests, listings, entry points and targeted searches, including CI and config. Skip vendored deps, virtualenvs, caches, build output, binaries, checkpoints and raw data; record exclusions. Never print secrets, keys, personal records or sensitive notebook output; report a suspected exposure by redacted location and remediation. Identify languages, package boundaries, build and test commands, deps and lockfiles, API, CLI and job entry points, stores and queues, deploy artifacts, and data, model, prompt and config assets. A manifest is not proof of what is installed or deployed.
3. **Trace behavior** with [inspection-checks.md](references/inspection-checks.md) (backend and DS sections as applicable). Follow at least one critical journey from input through validation, auth, business logic, persistence or queue, response and side effects, plus one failure or duplicate path; map process and I/O IDs and record contracts with file and symbol evidence. For ML, trace ingestion, splits, training or retrieval, evaluation, lineage and consumption. Mark where a trace stops instead of inventing a route; check entry points and dynamic loading before calling code dead.
4. **Compare with accepted logic.** Describe each discrepancy as observed implementation vs intended rule ID; never promote undocumented code into an accepted rule. Note coding practices that matter: typed and validated boundaries, modularity, error contracts, cleanup, async blocking, transactions and idempotency, config, logging. Follow the existing stack; do not mandate a rewrite.
5. **Verify proportionally.** Default to static inspection. Read scripts, test config, fixtures and hooks before running anything, because tests and imports can write, download or reach production. Run only bounded existing checks in an isolated environment; do not install packages, run notebooks, unpickle models, train, download, start services, migrate, call paid APIs, attack, load test or deploy without explicit scope. Record "not run" with the reason, and keep setup failures apart from application defects. A CI file or test name proves declared automation, not a pass.
6. **Write findings** after reading [evidence-and-triage.md](references/evidence-and-triage.md): stable ID, category, component and rule, evidence and its level, confidence, impact, action, verification method, dependencies. Separate observed defects, contract or doc conflicts, hypotheses and unassessed areas; qualify any "missing control" by the scope searched. Rank correctness, data validity, security and recovery above style; a missing preferred framework is not severity. Propose experiments instead of inventing benchmarks, accuracy, attack success or capacity. Order next steps by dependency, blockers first.
7. **Deliver** with [assessment-report.md](assets/assessment-report.md), compressed for small tasks: scope, revision and limits, component map and traced journeys, logic-vs-code discrepancies, findings and actions, executed vs planned checks, unknowns. Give the coding skill the logic revision, rule IDs, file and symbol locations, contract gaps and required validation. If docs are in scope, record observed implementation links, status and open discrepancies in `PROJECT_LOGIC.md` (accepted decisions go through the requirements skill's logic handoff) and keep only resume state in `WORK_PROGRESS.md`.

## Hand off

State readiness for the named next activity only (ready, conditionally ready, blocked with the minimum missing evidence); no universal readiness score. Report any mutations and their authorization. Fixes, new tests, upgrades, design and deployment are separate requests.

Usually next: [ds-requirements-analysis](../ds-requirements-analysis/SKILL.md), [ds-system-architecture](../ds-system-architecture/SKILL.md).
