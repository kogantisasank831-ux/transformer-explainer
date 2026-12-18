---
name: ds-system-architecture
description: Design system boundaries, flows and contracts from accepted requirements, or review an existing design for risks. Use for architecture design or review.
---

# System Architecture

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

- Preserve the project's stack/team/resource constraints. Missing a preferred technology or stylistic pattern is not itself a defect.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| design | Choose components, boundaries, flows and alternatives | [references/design.md](references/design.md) |
| review | Evidence-based review of an existing or proposed design | [references/review.md](references/review.md) |

## Hand off

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-api-contract-design](../ds-api-contract-design/SKILL.md), [ds-nonfunctional-requirements](../ds-nonfunctional-requirements/SKILL.md).
