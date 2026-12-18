---
name: skill-router
description: Pick and load the right engineering workflow from the 71-skill bank in skills/ without reading the whole library. Use before requirements, design, coding, testing, security, release, operations or ML/GenAI work in this repository.
---

1. Read `skills/INDEX.md` (about 1.5k tokens) and, once per session, `skills/_shared/BASELINE.md`. Do not read `skills/README.md` or `skills/CATALOG.md` to choose.
2. Pick at most two skills for the current step. For a small, well-specified fix, pick none.
3. Read `skills/ds-<name>/SKILL.md`. If it has a mode table, read only the chosen mode's reference. Open its `references/` or `assets/` files only when a step in it calls for them, and only the one named.
4. When the step is done and the next step needs a different skill, load that one then; do not preload later steps.
5. For a project's own logic, read `WORK_PROGRESS.md` first, then grep `PROJECT_LOGIC.md` for the IDs in flight instead of reading it whole.
