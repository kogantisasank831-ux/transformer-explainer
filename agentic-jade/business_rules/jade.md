# JADE search

Source: Zhang and Sanderson, "JADE: Adaptive Differential Evolution With Optional External Archive", 2009, Table I.
Code: `core/jade.py`. Tests: `tests/unit/test_jade.py`.

- **BR-JADE-001** (accepted): mutation is current-to-pbest/1. The second difference vector comes from the population and the archive together.
- **BR-JADE-002** (accepted): CR and F are drawn per individual around means that move towards the values that succeeded. Without a success the means stay (the paper leaves this case open).
- **BR-JADE-003** (accepted): a component outside its bound moves to the midpoint between the bound and the parent.
- **BR-JADE-004** (proposed): the evaluation budget is exact. If less than a generation is left, only that many individuals are tried.
- **BR-JADE-005** (proposed): a result that is not a finite number counts as the worst value. So does a candidate for which the simulation raises `SimulationFailed`. Any other exception ends the run.
- **BR-JADE-006** (proposed): several simulations can run at the same time in separate processes. The result is the same as with one.
