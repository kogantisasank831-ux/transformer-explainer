# Business rules index

One file per domain area, e.g. `orders.md`. Each rule has a stable ID and is cited by the code and tests that implement it.

| Area | File | Rule IDs | Owner |
|---|---|---|---|
| [area] | [area].md | BR-[AREA]-001.. | [name] |

## Rule format (in each area file)

```
### BR-AREA-001: [short title]
- Status: proposed | accepted | superseded (by BR-AREA-00N)
- Accepted: [YYYY-MM-DD, by whom, link]
- Rule: [one testable statement]
- Examples: [input → expected outcome]
- Implemented in: src/{{PACKAGE}}/core/[module].py
- Tested in: tests/unit/[test file]
```
