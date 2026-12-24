# Reuse of previous runs

Code: `core/warm_start.py`. Tests: `tests/unit/test_warm_start.py`.

- **BR-WARM-001** (proposed): a run may reuse runs with the same number of variables and the same problem name, best first, then runs of the same family, newest first. Nothing else is reused.
- **BR-WARM-002** (accepted): the best points of previous runs form part of the initial population. Proposed detail: points must differ and lie inside the current bounds.
- **BR-WARM-003** (proposed): when there are too few such points, the reused share is filled with points around them, each at its own random distance. At least half of the population is always random.
- **BR-WARM-004** (proposed): reused points are measured again. Stored values are never compared with new ones by the search.
