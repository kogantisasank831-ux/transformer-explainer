---
name: ds-ml-data-training
description: Validate ML data and features, then make training and experiments reproducible. Use before or during model training.
---

# ML Data and Training

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Protect personal, confidential, licensed, and model-sensitive data and keep mutations within the explicitly authorized environment and scope.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| data | Data and feature correctness, leakage, point-in-time joins | [references/data.md](references/data.md) |
| training | Reproducible training runs, seeds, environments, lineage | [references/training.md](references/training.md) |

## Hand off

Never claim decommissioning, data fitness, reproducibility, model approval, or inference optimization from a plan, successful command, tracked run, aggregate score, or theoretical calculation alone.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-model-evaluation-release-gates](../ds-model-evaluation-release-gates/SKILL.md), [ds-model-serving-inference-optimization](../ds-model-serving-inference-optimization/SKILL.md).
