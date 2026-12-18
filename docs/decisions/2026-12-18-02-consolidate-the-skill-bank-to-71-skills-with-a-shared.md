# D-20261218-02: Consolidate the skill bank to 71 skills with a shared baseline

- Date: 2026-12-18
- Status: accepted
- Decided by: Sasank (chose "All as proposed" on the consolidation proposal, 2026-12-18)
- Related IDs: TOOLKIT-033; follows D-20261218-01
- Supersedes: none

## Context
A review of all 91 skills found 35% of SKILL.md text was the same boundary and handoff policy repeated in nearly every skill, and several clusters (five test types; deploy, rollout and rollback; CI and CD; and others) covered one workflow in separate packages.

## Options considered
- Keep 91 skills and only trim text: lower risk, but choosing between near-neighbors stays hard.
- Shared baseline plus 14 merges into multi-mode skills (chosen).

## Decision
- `skills/_shared/BASELINE.md` and `RECORD.md` hold the shared policy; every skill links them (the validator checks this).
- 34 skills merged into 14; each merged SKILL.md has a mode table and loads only the chosen mode's reference. Old names map to new ones in `skills/INDEX.md`.
- Descriptions under 200 characters; every skill ends with "Usually next".
- SKILL.md text: 623 KB to 316 KB; median 6.2 KB to 4.2 KB.

## Consequences
Old invocation names no longer exist as folders. 40 skills are still over the 4 KB target; rewriting them as plain numbered steps continues as follow-up work (ds-requirements-analysis done first: 11.7 KB to 6.3 KB).
