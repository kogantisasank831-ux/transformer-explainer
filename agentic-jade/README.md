# agentic-jade

Minimizes or maximizes a function you cannot differentiate, with [JADE](https://troja.uksw.edu.pl/zasoby/SL2014-ZhangSanderson2009.pdf)
(adaptive differential evolution). Two things are added to the algorithm:

- **A language model sets the hyperparameters.** Use Claude, any other model, or a local one. It plans the run (population size, p, c, CR, F, archive, how much to reuse)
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

result = agentic_jade.optimize(
    cost, lower=[-10, -10], upper=[10, 10],
    name="my-cost",               # later runs with this name learn from this one
    description="Smooth, two variables, cheap to evaluate.",
)
print(result.x, result.fitness, result.stop_reason)
for decision in result.decisions:
    print(decision.stage, decision.source, decision.applied, decision.reason)
```

Or from the command line, with a test function or your own `module:function`:

```
agentic-jade run rastrigin --budget 6000
agentic-jade run my_module:cost --lower -10 --upper 10 --dim 2
agentic-jade history
agentic-jade bench --advisor rules
```

- **Advisor:** `claude` (default), `llm` (any other model, see below), `rules` (offline, fixed rules) or `plain` (the paper's settings, no reuse; the baseline).
  Without credentials or when the model fails, the rules take over and the decision says so.
- **Previous population:** every run belongs to a simulation day, today unless you pass `day="2026-12-24"`. By default all
  stored runs count, that day's first. To use only certain ones, pass `previous=`: `"same-day"`, a day such as
  `"2026-12-23"`, a run number, your own `agentic_jade.Population(points, values, day)`, or a list of these. On the command
  line: `--day`, `--previous` and `--previous-file population.csv`. If the problem does not change from day to day, use one
  fixed `day` for all runs.
- **What the model learns from them:** the day, how the best value developed, how spread out the final population was, its
  best, median and worst value, the settings, and what was changed during the run.
- **Names:** use a new `name` when the objective changes. Give variants, such as the same model on new data, a common
  `family` and they learn from each other.
- **When it stops:** at 5% better than the best of the initial population or after 5000 simulations, whichever comes first.
  A first run, without points of previous runs, ignores the 5%, because random points are easy to beat. Change the numbers with
  `improvement=0.1` or `None` and `budget=2000` (`--improvement 10` or `0`, `--budget 2000`).
- **To maximize,** pass `maximize=True` (`--maximize`).
- **What the model sees:** the problem's name and description, its size, range widths, and numbers about runs. Never your code
  or any candidate solution.
- **Calls:** one plus one per review, so five by default (`reviews=4`).

## Start from what the plant runs with now

Pass the settings the plant runs with as `current`, one value per variable, or a list of several operating points:

```python
result = agentic_jade.optimize(simulate, lower, upper, name="plant", maximize=True, current=[610, 25, 4.0])
print(result.current_fitness, "->", result.fitness)      # what the current settings give, and the best found
```

Generation 0 then holds, in this order: the current settings, the best points of recent runs (today's first, then the newest days), points
close to both, and random points for the other half. All of them are simulated again, because an earlier day's result can be wrong
today. The earlier results decide which points are picked and tell the model how the simulation has been performing. Current settings
alone do not switch on the 5% rule: without points of previous runs, a run uses all its simulations. On the command line: `--current 610 25 4.0`, or `--current-file now.csv` with one operating
point per row.

## On your laptop, with an LLM key

```
git clone https://github.com/kogantisasank831-ux/transformer-explainer.git
cd transformer-explainer/agentic-jade
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[llm,claude]"
```

Set the key in the same terminal, never in a file you commit (Windows PowerShell: `$env:LLM_API_KEY = "..."`):

| Model | Key | Add to the command |
|---|---|---|
| OpenAI | `export OPENAI_API_KEY=...` | `--advisor llm --model MODEL` |
| Another provider | `export LLM_API_KEY=...` | `--advisor llm --model MODEL --base-url URL` (the provider's OpenAI-compatible address) |
| Claude | `ant auth login` or `export ANTHROPIC_API_KEY=...` | nothing, it is the default |

Then try it on the made-up plant, starting from settings that work but earn little:

```
cd examples
agentic-jade run plant:cost --pass-day --workers 4 --budget 800 --current 610 610 610 620 620 620 0.2 0.2 25 0.3 4 3 --advisor llm --model MODEL
```

The first line shows who decided. If it says `rules (... failed: ...)`, the model did not answer and the reason follows.

## Any language model

`advisor="llm"` works with every model behind an OpenAI-compatible chat API, which many providers and local servers offer. Install it
with `pip install -e '.[llm]'`.

```python
agentic_jade.optimize(cost, lower, upper, name="my-cost", advisor="llm", model="MODEL")          # OpenAI, reads OPENAI_API_KEY
agentic_jade.optimize(cost, lower, upper, name="my-cost", advisor="llm", model="MODEL",
                      base_url="http://localhost:11434/v1")                                     # for example Ollama
```

With a `base_url` the key is read from `LLM_API_KEY`, so an OpenAI key never reaches another provider. On the command line:
`--advisor llm --model MODEL --base-url URL`. For anything else, pass your own function as the advisor. It gets the system prompt and
the message, and returns the model's text:

```python
agentic_jade.optimize(cost, lower, upper, name="my-cost", advisor=lambda system, message: my_model(system, message))
```

Claude's answers are held to the schema by its API. Other models are asked for JSON in the prompt; an answer that does not fit is
sent back once, and then the rules decide.

## Your simulation

Any Python function that takes the settings and returns one number works. A DLL does too, when a Python function calls it
with `ctypes`; this has not been tried yet.

- **Slow:** `workers=4` (`--workers 4`) runs four simulations at once, each in its own process. The function must then be at the
  top level of a module, and a script needs the usual `if __name__ == "__main__":`.
- **Fails for some settings:** raise `agentic_jade.SimulationFailed`; that candidate counts as the worst. Other errors end the
  run, and what was found so far is stored.
- **Depends on the day:** `pass_day=True` (`--pass-day`) calls the function with `day="2026-12-24"`.

[examples/plant.py](examples/plant.py) is a made-up chemical plant to try this on: three reactor beds that can run away, a recycle
stream, 12 settings and conditions that change by day.

```
cd examples
agentic-jade run plant:cost --pass-day --workers 4 --day 2026-12-23
agentic-jade run plant:cost --pass-day --workers 4 --day 2026-12-24 --previous 2026-12-23
```

## Results

With the paper's settings the JADE core reproduces the paper's results. Reusing runs reached the same quality
much earlier when the optimum was the same or near, and cost little when it was far. On the plant, starting from the day
before gave a clearly higher profit than a fresh run of the same length, and about the same as a fresh run of twice the length. See [docs/BENCHMARK.md](docs/BENCHMARK.md).
**No run with a real language model has been made yet**, so its benefit over the fixed rules is unknown:
`agentic-jade bench --advisor claude --repeats 5` measures it (500 calls).

## Test

```
pip install -e '.[dev]'
python -m pytest
```

Folder guide: `CLAUDE.md`. Accepted behavior: `PROJECT_LOGIC.md` and `business_rules/`. Reasons: `decisions/DECISION_LOG.md`.
