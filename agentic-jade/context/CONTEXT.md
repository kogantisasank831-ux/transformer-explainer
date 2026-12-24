# Context

- Goal: find good solutions with fewer objective evaluations, without hand-tuning JADE, and get better from run to run.
- User: Sasank, from Python or the command line on one machine.
- External systems: the Claude API, optional.
- Related work: [AutoEP](https://arxiv.org/abs/2509.23189) also lets LLMs control the hyperparameters of metaheuristics.
- Source: the request in the project thread of 2026-12-24.
- Open questions, all for Sasank:
  - Q-001: which real problem should this optimize first? Defaults were tuned on test functions only.
  - Q-002: is Claude the right LLM, and which model at which cost?
