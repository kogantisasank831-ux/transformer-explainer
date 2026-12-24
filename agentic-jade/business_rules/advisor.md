# Advisor

Code: `core/advisors.py`, `core/limits.py`, `adapters/claude_advisor.py`. Tests: `tests/unit/test_optimizer.py`, `tests/contract/test_claude_advisor.py`.

- **BR-ADV-001** (accepted): an LLM chooses the hyperparameters before the run. Proposed detail: it also reviews the run at evenly spaced points, four by default.
- **BR-ADV-002** (proposed): code limits every value: population 10 to 500 with at least 20 generations, p 0.02 to 0.5, c 0.01 to 0.5, CR mean 0 to 1, F mean 0.1 to 1, reused share and restart share at most 0.5. A limited value is reported in the decision.
- **BR-ADV-003** (proposed): a failing LLM never stops a run. The fixed rules decide instead and the decision names the failure. After a permanent failure, such as missing credentials, the LLM is not asked again in that run.
- **BR-ADV-004** (proposed): the fixed rules use the paper's settings, half of the population from previous runs, and restart the worst half only when the population collapsed and stopped improving.
