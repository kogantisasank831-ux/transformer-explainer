# D-20261224-08: Develop against a slow plant simulation in Python

- Date: 2026-12-24
- Status: proposed
- Decided by: Sasank asked for a harder, slow Python function; the plant is Claude's proposal
- Related IDs: BR-JADE-005, BR-JADE-006, Q-001
- Supersedes: none

## Context
A simulation can be a Python function, a DLL made by a chemical engineer to simulate a plant, or something else. For now the owner wants a Python function that takes time to run and to converge.

## Options considered
- An invented reactor plant with recycle, 12 settings and conditions that change by day. Chosen.
- A published benchmark plant: better known, but needs a Fortran or DLL model, or a large port.
- A test function with an artificial delay: slow, but no failures and no meaning.

## Decision
`examples/plant.py`. Simulations can run in several processes, and a candidate that cannot be simulated raises `SimulationFailed` and counts as the worst value. Any other exception still ends the run, so that bugs are not hidden.

## Consequences
A DLL can be called from a Python function with `ctypes`; nothing else has to change. A simulator that hangs is not stopped yet.
