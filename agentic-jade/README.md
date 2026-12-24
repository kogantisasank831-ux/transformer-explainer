# agentic-jade

Minimizes a function you cannot differentiate, with [JADE](https://troja.uksw.edu.pl/zasoby/SL2014-ZhangSanderson2009.pdf)
(adaptive differential evolution). Two things are added to the algorithm:

- **Claude sets the hyperparameters.** It plans the run (population size, p, c, CR, F, archive, how much to reuse)
  and reviews the search a few times, when it can change values or restart part of the population.
- **Previous runs seed the next one.** Every run is stored, and its best points form part of the next initial population.

## Run

Needs Python 3.11 or newer.

```
pip install -e '.[claude]'
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

```python
import agentic_jade

def cost(x):                      # x is a numpy array; return one number to minimize
    return (x[0] - 3) ** 2 + (x[1] + 1) ** 2

result = agentic_jade.minimize(
    cost, lower=[-10, -10], upper=[10, 10], budget=2000,
    name="my-cost",               # later runs with this name learn from this one
    description="Smooth, two variables, cheap to evaluate.",
)
print(result.x, result.fitness)
for decision in result.decisions:
    print(decision.stage, decision.source, decision.applied, decision.reason)
```

Or from the command line, with a test function or your own `module:function`:

```
agentic-jade run rastrigin --budget 6000
agentic-jade run my_module:cost --lower -10 --upper 10 --dim 2 --budget 2000
agentic-jade history
agentic-jade bench --advisor rules
```

- **Advisor:** `claude` (default), `rules` (offline, fixed rules) or `plain` (the paper's settings, no reuse; the baseline).
  Without credentials or when Claude fails, the rules take over and the decision says so.
- **Previous population:** every run belongs to a simulation day, today unless you pass `day="2026-12-24"`. By default all
  stored runs count, that day's first. To use only certain ones, pass `previous=`: `"same-day"`, a day such as
  `"2026-12-23"`, a run number, your own `agentic_jade.Population(points, values, day)`, or a list of these. On the command
  line: `--day`, `--previous` and `--previous-file population.csv`. If the problem does not change from day to day, use one
  fixed `day` for all runs.
- **What Claude learns from them:** the day, how the best value developed, how spread out the final population was, its
  best, median and worst value, the settings, and what was changed during the run.
- **Names:** use a new `name` when the objective changes. Give variants, such as the same model on new data, a common
  `family` and they learn from each other.
- **To maximize,** return the negative value.
- **What Claude sees:** the problem's name and description, its size, range widths, and numbers about runs. Never your code
  or any candidate solution.
- **Calls:** one plus one per review, so five by default (`reviews=4`).

## Results

With the paper's settings the JADE core reproduces the paper's results. Reusing runs reached the same quality
much earlier when the optimum was the same or near, and cost little when it was far. See [docs/BENCHMARK.md](docs/BENCHMARK.md).
**No run with the real Claude API has been made yet**, so its benefit over the fixed rules is unknown:
`agentic-jade bench --advisor claude --repeats 5` measures it (500 calls).

## Test

```
pip install -e '.[dev]'
python -m pytest
```

Folder guide: `CLAUDE.md`. Accepted behavior: `PROJECT_LOGIC.md` and `business_rules/`. Reasons: `decisions/DECISION_LOG.md`.
