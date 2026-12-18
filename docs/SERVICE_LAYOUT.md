# Standard service layout

Every new service or project uses this layout so that core code, shared code, business rules, context and decisions are never mixed. Create it with:

```
python skills/tools/new_service.py <service-name> --dest <parent-dir>
```

```
<service>/
├── CLAUDE.md            entry point for agents: what to read, in what order
├── README.md            what the service does and how to run it
├── PROJECT_LOGIC.md     index of accepted logic: rule/process/IO IDs → files, status, gate
├── WORK_PROGRESS.md     current resume point only (one active item)
├── context/             WHY and WHO: domain background, actors, constraints, glossary, SRS links
├── business_rules/      WHAT: accepted rules, one file per domain area, IDs BR-<AREA>-NNN
├── contracts/           INPUT/OUTPUT: API, event, file and schema definitions
├── decisions/           WHEN and WHY: dated decision records + DECISION_LOG.md
├── src/<package>/
│   ├── core/            domain logic that implements business_rules; no I/O, no framework imports
│   ├── common/          cross-cutting helpers: config, logging, errors, ids, clock, shared types
│   ├── adapters/        all I/O: database, HTTP clients, queues, storage, model providers
│   └── entrypoints/     API routes, CLI, workers: wiring only, no business logic
├── tests/
│   ├── unit/            core and common; includes the layering test
│   ├── integration/     adapters against real dependencies
│   └── contract/        contracts/ checked against producers and consumers
└── ops/                 runbooks, deploy config, dashboards, alerts
```

## Rules

1. **Dependency direction.** `entrypoints → core, adapters, common`; `adapters → core, common`; `core → common`; `common →` nothing in the package. `tests/unit/test_layering.py` fails the build when `core` or `common` imports outward.
2. **One home per fact.** A business rule lives once in `business_rules/` with an ID. Code and tests cite the ID (`# BR-ORDER-003`); `PROJECT_LOGIC.md` lists IDs and status but does not copy rule text.
3. **Context is not rules.** `context/` explains the domain and constraints; only accepted, testable statements go in `business_rules/`.
4. **Every significant decision is dated.** Use `skills/tools/log_decision.py`. Files are named `YYYY-MM-DD-NN-slug.md` and listed in `decisions/DECISION_LOG.md`, newest last. Superseded decisions stay, marked `superseded`.
5. **Other languages** keep the same top-level folders and the same four source layers, named in that language's convention.

## Reading order for an agent (token budget)

1. `WORK_PROGRESS.md` (small; says what is in flight).
2. The rows of `PROJECT_LOGIC.md` for the IDs in flight, found with grep, not the whole file.
3. Only the `business_rules/` and `contracts/` files those IDs point to.
4. `context/` and `decisions/` only when a rule's reason is unclear or a decision is being changed.
