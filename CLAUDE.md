# Claude Code guidance

This repository holds a 71-skill engineering bank in `skills/` plus several projects. Load as little as possible.

## Token budget rules

- Do not read `AGENTS.md`, `skills/README.md`, `skills/CATALOG.md` or `docs/END_TO_END_PROJECT_LIFECYCLE.md` whole. Grep for the section you need.
- Choose skills from `skills/INDEX.md` (or the `skill-router` skill), and read `skills/_shared/BASELINE.md` once per session instead of re-reading policy in each skill. Merged skills have modes: load only the mode you need. Load at most two `SKILL.md` files per step, and a reference file only when the skill step names it.
- Start a session with the nearest `WORK_PROGRESS.md` (small). Grep `PROJECT_LOGIC.md` for the IDs in flight instead of reading it whole.
- Small, well-specified fixes need no skill and no lifecycle exercise.
- Use the scripts instead of writing boilerplate: `skills/tools/new_service.py` (new service layout), `skills/tools/log_decision.py` (dated decisions).

## New services and decisions

- Every new service uses the layout in `docs/SERVICE_LAYOUT.md`: `core/`, `common/`, `adapters/`, `entrypoints/` in source; `business_rules/`, `context/`, `contracts/`, `decisions/` beside it.
- Log each significant decision with `log_decision.py`; records are named by date and listed in `decisions/DECISION_LOG.md`.

## Project memory files

- `PROJECT_LOGIC.md`: durable accepted rules, processes, I/O contracts, implementation status (`not_started`, `active`, `implemented`, `parked`, `superseded`), separate verification status, code/test links, change-impact notes.
- `WORK_PROGRESS.md`: only the current active or blocked item, branch/commit/dirty state, checks run, blockers and the exact next action. Checkpoint it after material discoveries and before stopping; move stable facts to `PROJECT_LOGIC.md`.
- Do not infer accepted behavior from code, a database, chat or an old checkpoint. An answer is not acceptance, `implemented` is not `verified`, `released` is not `production_verified`.

## Delivery gates

For a new product, consequential feature or productionization, follow the G0–G7 gates in `docs/END_TO_END_PROJECT_LIFECYCLE.md` (read only the current gate's section). Record the current gate in project logic and progress. Do not implement domain behavior for an affected slice until `G1_SRS_LOGIC`, `G2_ARCHITECTURE_CONTRACTS` and `G3_PLAN_TEST_STRATEGY` pass or explicitly permit that named independent slice. Release requires `G5_EXACT_CANDIDATE`; unit tests alone, stale evidence or smoke alone cannot permit deployment. Testing policy: `docs/TESTING_AND_RELEASE_POLICY.md`.
