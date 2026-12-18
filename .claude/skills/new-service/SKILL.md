---
name: new-service
description: Create a new service or project with the standard folder layout (core, common, adapters, entrypoints, business_rules, context, contracts, dated decisions). Use when starting any new service, API, worker or data product.
---

1. Run `python skills/tools/new_service.py <name> --dest <parent-dir>` (lowercase, dashes; `--package` overrides the Python package name). It refuses a non-empty folder.
2. The layout and its rules are in `docs/SERVICE_LAYOUT.md`; read it only if the user asks why or the layout must change.
3. Fill `context/CONTEXT.md` from what the user gave you; put only accepted, testable statements in `business_rules/` with IDs.
4. Run `python -m pytest` inside the new service; the layering test must pass.
5. For the rest of the build, continue with the skill-router (next step is usually `ds-requirements-analysis`).
