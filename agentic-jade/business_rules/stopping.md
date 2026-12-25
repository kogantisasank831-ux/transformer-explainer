# When a run ends

Code: `core/optimizer.py`, `core/jade.py`. Tests: `tests/unit/test_optimizer.py`, `tests/integration/test_history_and_cli.py`.

- **BR-STOP-001** (accepted 2026-12-25, Sasank): a run ends when the best value is 5% better than the best value of the initial population, larger when maximizing and smaller when minimizing. Proposed details: 5% of the size of that first value; checked after every generation; if the whole initial population fails, the first value that can be computed counts instead; a first value of exactly 0 has no percentage, so the rule never applies.
- **BR-STOP-002** (accepted 2026-12-25, Sasank): otherwise a run ends after 5000 simulations. One simulation is one iteration.
- **BR-STOP-003** (proposed): both numbers can be changed, and a run can also end at a target value. The result says which rule ended it.
- **BR-STOP-004** (accepted 2026-12-25, Sasank): the 5% rule does not apply to a run whose initial population has no points of previous runs. Proposed: settings the plant runs with now (BR-WARM-006) do not count as such points. It uses all its simulations, or ends at the target.
