---
name: ds-prompt-structured-output-engineering
description: Design prompts and structured outputs with schemas, validation, versioning and evaluation. Use for any LLM call in a product.
---

# Prompt and Structured-Output Engineering

Design LLM calls as versioned, tested contracts: a deterministic prompt builder, a consumer-owned output schema, and code that enforces meaning and authority.

Apply [the shared baseline](../_shared/BASELINE.md) and [the AI baseline](../_shared/AI_BASELINE.md) first.

## Steps

1. **Define the contract.** Read [checks.md](references/checks.md). Record the task, supported and excluded inputs, authoritative policy, expected output, consumer and side effects, failure and abstention behavior, latency and cost limits, languages, and the quality acceptance source. Keep deterministic business rules in code or project logic, not in the prompt.
2. **Bind the full request identity**: model and revision, tokenizer and chat template, API and SDK version, generation settings, tool definitions, system template, examples, schema dialect and version, prompt and config digest. Tag each segment as trusted instruction, application state, user input, retrieved or tool data, prior model output or example, and keep that provenance through assembly.
3. **Assemble deterministically.** One typed builder with named required and optional variables, encoding and size rules and stable ordering, shared by evaluation and production; no ad hoc concatenation or notebook state. Delimiters, tags and escaping are not security boundaries. Keep instructions short, consistent and testable (task, allowed evidence, uncertainty and abstention, output contract, tool limits), with changing data apart from stable text. Add examples only when they measurably help, and test for copying, order bias and contradictions. Never embed secrets or personal records. Define how multi-turn state is selected, summarized (labeled as derived) and expired, keeping critical constraints and user decisions.
4. **Make outputs schema-first.** The consumer owns the schema, written before the wording: pinned dialect or provider subset, required fields, closed or open objects, bounds, enums, null vs absent, units, IDs, timestamps, version field, discriminated variants, compatibility policy. Prefer native structured output or tool-argument constraints and record unsupported keywords. JSON mode is not schema enforcement: always validate the instance in code, including refusal, filter, timeout, cancellation and truncation paths.
5. **Enforce meaning in code.** After structure, check cross-field invariants, referenced objects, authorization, tenant ownership, state transitions, units, allowed actions and policy. Generated URLs, queries, code, filenames and tool arguments are untrusted input to their interpreters.
6. **Repair only within bounds.** Re-ask with the validation error and original evidence rather than regex-guessing fields; cap attempts, tokens, time and cost; prevent duplicate side effects; keep the original failure; end with a typed error or safe abstention. Never repair a forbidden action into an executable one.
7. **Evaluate.** A versioned set from accepted use cases and production failures (ordinary, boundary, ambiguous, missing evidence, contradictory, multilingual, long context, adversarial instructions, schema edges, refusal, truncation, provider errors), with a locked release split and no sensitive data. Score parse and schema validity separately from correctness, groundedness, task success, abstention, unsafe actions, compatibility, latency, tokens and cost, by slice with uncertainty. Calibrate judges and record their identity.
8. **Test and release like code.** Unit tests for rendering and validators, contract tests for consumers and tool arguments, repeated model runs where behavior is stochastic; a snapshot match is not quality. Compare the exact candidate with the baseline, including refusal shifts and error distributions. Version prompt, examples, schema and evaluator separately but record the deployable bundle; roll out progressively where risk warrants and monitor validation failures, repair rate, refusals, quality, unsafe actions, latency and cost by slice.

## Hand off

Record the result in [the record template](assets/record.md) plus the [shared handoff fields](../_shared/RECORD.md).

Usually next: [ds-rag-engineering-evaluation](../ds-rag-engineering-evaluation/SKILL.md), [ds-model-evaluation-release-gates](../ds-model-evaluation-release-gates/SKILL.md).
