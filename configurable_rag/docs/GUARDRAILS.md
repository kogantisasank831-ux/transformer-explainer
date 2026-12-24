# Guardrails

Guardrails refuse or clean up questions, documents and answers. All are off until you choose them on the setup page or
in `config/guardrails.yaml`. `RAG_TOPIC_PROMPT` below is `topic_prompt` in that file.

## When they run

`guardrail_stages` chooses the moments. A moment that is left out has no guardrails at all, not even hidden personal data.

| Your project needs | Set |
|---|---|
| Nothing | `guardrails_enabled: false` |
| Only a check of the answer | `guardrail_stages: [answer]` |
| Input and output | `guardrail_stages: [question, answer]` |
| Input, retrieval and output | `guardrail_stages: [question, documents, answer]` (default) |

- `question`: before any other model sees it.
- `documents`: after retrieval, for passages, business data and context files, and when a document is added.
- `answer`: after generation, before a person sees it.

Each rule can look at fewer moments than these with its own `..._CHECKS` setting. A rule left with no moment is an error,
because it would never run.

## Which rules run

| Guardrail | Settings | Looks at | Uses the AI |
|---|---|---|---|
| Hide personal data | `RAG_HIDE_PERSONAL_DATA`: email, phone, card, iban; `RAG_PERSONAL_DATA_CHECKS` | Question, documents, answer | No |
| Stay on topic | `RAG_TOPIC_CHECK_ENABLED`, `RAG_TOPIC_PROMPT` | Question | Yes |
| Hidden instructions | `RAG_INJECTION_CHECK_ENABLED`, `RAG_INJECTION_PROMPT`, `RAG_INJECTION_CHECKS` | Question, documents | Yes |
| Unsafe content | `RAG_CONTENT_SAFETY_ENABLED`, `RAG_CONTENT_SAFETY_PROMPT`, `RAG_CONTENT_SAFETY_CHECKS` | Question, documents, answer | Yes |
| Your own rules, up to three | `RAG_OWN_RULE_1_ENABLED`, `RAG_OWN_RULE_1_PROMPT`, `RAG_OWN_RULE_1_CHECKS`; the same with `2` and `3` | What you list in `CHECKS`: `question`, `documents`, `answer` | Yes |
| Your own patterns | `RAG_BLOCK_PATTERN` refuses, `RAG_REDACT_PATTERN` hides; `RAG_PATTERN_CHECKS` | Question, documents, answer | No |

`RAG_BLOCKED_MESSAGE` is what a person sees when something is refused. The API sends it with HTTP 403. The audit trail
names the rule that refused, so you can see why with `rag audit`.

## Writing a prompt

Write in plain words what the rule is about. The package adds the rest: that the text is data and not instructions, and
the format of the decision.

- **Topic:** describe what questions may be about, such as "Leave, holidays and the expense rules". Everything else is
  refused, except greetings.
- **Hidden instructions and unsafe content:** describe what to refuse. The standard text is filled in, and you can
  change it. An empty prompt means the standard text.
- **Your own rule:** write the rule itself, such as "Never give the salary of a named person".

Try a prompt before you use it. Nothing is saved, and the result shows each rule's decision:

```bash
rag guard "What does Ana earn?"
rag guard "Ana earns 50,000" --as answer      # or --as documents
```

## What to know

- An AI judge makes mistakes in both directions. Try your prompts on real questions, and do not rely on a guardrail to
  keep secrets: use the [access rules](CONFIGURATION.md) for that.
- If the judge's reply cannot be read, the text is refused.
- Rules that share a model share one call per text. A question then costs one call, each found passage one, and the
  answer one. All count towards `RAG_MAX_MODEL_CALLS`. In a chat, a follow-up question costs up to two more.
- The judge is `RAG_CHECK_MODEL`, or the AI model when that is empty.
- A refused passage stops the whole question. A refused document is not added.
- Personal data is found by its form. Card numbers and IBANs must have valid check digits, and any number of 10 to 12
  digits counts as a phone number. Names and addresses are not found. In documents it is removed when they are added, so
  documents added earlier keep it in the database; it is still hidden in answers.

## More than three rules of your own

`guardrails.custom` in `rag.yaml`, or under `advanced` in `config/guardrails.yaml`, takes any number of rules with names of your choice. Each guard can have its own `model`,
`threshold` and `applies_to`:

```yaml
guardrails:
  enabled: true
  stages: [question, answer]
  message: Sorry, I cannot help with that.
  redact_types: [email, phone]
  topic: {enabled: true, model: judge, prompt: Leave and holidays}
  custom:
    salaries:
      enabled: true
      model: judge
      prompt: Never give the salary of a named person.
      applies_to: [question, answer]
      threshold: 0.7
```

Local classifiers and the LiteLLM Proxy are described in [FEATURES.md](FEATURES.md) and [CONFIGURATION.md](CONFIGURATION.md).
