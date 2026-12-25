# LLM advisor, version 1

One stateless request per decision. The answer must match a JSON schema.

| Advisor | How | Schema |
|---|---|---|
| `claude` | Anthropic Messages API | enforced by the API |
| `llm` | OpenAI-compatible chat completions, system and user message | in the prompt; the last fitting JSON object counts, an unusable answer is sent back once |
| a function | gets system prompt and message, returns text | as for `llm` |

| Request | Sent | Answer |
|---|---|---|
| Start | name, family, description, day, number of variables, smallest and largest range width, stop rule, allowed population, up to 12 previous runs: day, relation to this run, progress, failed evaluations, spread and values of the final population, settings, changes at reviews | reason, pop_size, p, c, mu_cr, mu_f, use_archive, seed_fraction |
| Review | the same description, the state of the search, earlier decisions of this run | reason, p, c, mu_cr, mu_f (null keeps the current value), restart_fraction |

- All values are sent as minimized: for an objective to maximize, they are its negative.
- Never sent: the objective's code, candidate solutions, exact bounds.
- Answers are limited in code afterwards (BR-ADV-002).
- Failures: any API error, refusal, cut-off or invalid answer becomes an `AdvisorError`. Bad credentials, no permission, unknown model and rejected request are permanent for the run.
- With a `base_url`, the key comes from `LLM_API_KEY` and never from `OPENAI_API_KEY`.
- The SDKs retry a request twice; each attempt may take up to 120 seconds.
