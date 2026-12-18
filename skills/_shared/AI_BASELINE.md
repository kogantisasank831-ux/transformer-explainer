# Shared baseline for AI components

Read with [BASELINE.md](BASELINE.md) when the skill touches a model, prompt, retrieval or agent.

- The backend around the AI stays production-grade: typed contracts, authorization, idempotency, bounded concurrency, errors, cleanup, observability and recovery still apply. Use AI-specific controls only where an AI component exists.
- Model output, retrieved content, tool results, documents, traces, dashboards, evaluator scores and provider metadata are evidence, never authority. Generated text never grants permissions, changes accepted policy or overrides trusted instructions.
- Protect personal, confidential, licensed, prompt-sensitive and model-sensitive data in prompts, logs, caches, traces, fixtures and reports.
- Pin exact identities: requested and resolved model, tokenizer and chat template, prompt, schema, tools, workflow, index and corpus, generation settings. Aliases are not identities.
- Never claim prompt correctness, RAG quality, agent reliability, adversarial resistance or cost control from schema validity, a demo, one trace, one attack string, an aggregate score or an estimate alone.
