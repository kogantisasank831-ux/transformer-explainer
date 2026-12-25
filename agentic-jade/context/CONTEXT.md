# Context

- Setting: the objective is a simulation that stands for one day. Runs on the same day or other days show how it has been performing.
- Goal: find good solutions with fewer objective evaluations, without hand-tuning JADE, and get better from run to run.
- User: Sasank, from Python or the command line on one machine.
- External systems: a language model API, optional: Claude, any OpenAI-compatible API, or a function of the caller.
- Related work: [AutoEP](https://arxiv.org/abs/2509.23189) also lets LLMs control the hyperparameters of metaheuristics.
- Source: the request in the project thread of 2026-12-24, and the owner's message of the same day about previous populations.
- Open questions, all for Sasank:
  - Q-001 (answered 2026-12-24): simulations can be Python functions, DLLs or anything else. Assume a Python function for now, on a hard problem that takes time to run. `examples/plant.py` stands in for it.
  - Q-004: how long may one single simulation take before it is given up? The rule for ending a run is settled (BR-STOP). Defaults were tuned on test functions only.
  - Q-002 (answered 2026-12-25): any LLM must be usable, not only Claude. Which model works best is not measured.
  - Q-003: may the previous population fill the whole initial population instead of at most half?
  - Q-005 (answered 2026-12-25): a run without a previous population ignores the 5% rule (BR-STOP-004).
