---
name: ds-frontend-quality
description: Make the UI correct, fast, accessible and compatible with supported browsers and devices. Use for frontend code quality, accessibility or browser checks.
---

# Frontend Quality

## Boundary

Apply [the shared baseline](../_shared/BASELINE.md) first.

Keep evidence privacy-safe, preserve normal failures, and keep mutations within the explicitly authorized environment, resources, duration, and blast radius.

Protect personal and confidential data and keep mutations within the explicitly authorized environment and scope.

## Choose the mode

Pick the one mode that matches the request and read only its reference file. Use a second mode only when the task truly spans both.

| Mode | Use when | Read |
|---|---|---|
| engineering | UI correctness, state, performance and build quality | [references/engineering.md](references/engineering.md) |
| accessibility | Accessibility claims verified with automated, manual and assistive-technology checks | [references/accessibility.md](references/accessibility.md) |
| compatibility | Behavior on the supported browsers, devices and viewports | [references/compatibility.md](references/compatibility.md) |

## Hand off

Never claim an incident resolved, a corrective action closed, a handover complete, savings realized, frontend quality achieved, or accessibility conformance from a document, tool score, estimate, or successful command alone.

Never claim compatibility, product acceptance, causal impact, documentation completeness, license permission, or compliance from one tool result, scan, test environment, or document alone.

Record the result in the mode's record template under `assets/` plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-ux-product-acceptance](../ds-ux-product-acceptance/SKILL.md), [ds-test-implementation](../ds-test-implementation/SKILL.md).
