# Reuse of previous runs

Code: `core/warm_start.py`. Tests: `tests/unit/test_warm_start.py`.

- **BR-WARM-001** (proposed): when the caller names nothing, a run may reuse runs with the same number of variables: first those of the same problem and day, best first, then other days of the problem, then the same family, both newest first. Values are ranked only within one problem and one day.
- **BR-WARM-002** (accepted): the best points of previous runs form part of the initial population. Proposed detail: points must differ and lie inside the current bounds.
- **BR-WARM-003** (proposed): when there are too few such points, the reused share is filled with points around them, each at its own random distance. At least half of the population is always random.
- **BR-WARM-004** (proposed): reused points are measured again. Stored values are never compared with new ones by the search.
- **BR-WARM-005** (accepted): the caller can provide the previous population, from the same day or another day. Proposed detail: it is named by day, by run number, or given directly, and then nothing else is used. Naming a day or run that is not stored is an error, except for the first run of the current day.
- **BR-WARM-006** (accepted 2026-12-25, Sasank): generation 0 starts from the settings the plant runs with now and from the populations of recent runs. Proposed details: current settings enter first and take at most half of the population; they must lie inside the bounds; the result reports their simulated value.
