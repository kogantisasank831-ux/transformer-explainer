# Cost levers

Read in step 5 of SKILL.md; measure each lever against the quality-cost set.

- **Prefix or prompt caching:** stable shared prefixes where the stack reuses them; measure computed vs cached tokens, latency and price. Define cache key, model, template and config identity, tenant and privacy boundary, TTL, invalidation, capacity. It saves compute, not transmitted context, and pricing is provider-specific.
- **Semantic response caching:** only for accepted equivalence classes, with authorization, freshness, locale, personalization, model and policy version and invalidation in the key. Validate quality and false-hit risk. Never share sensitive answers across tenants or skip a required current-state check.
- **Routing and cascades:** compare on locked representative slices; route on trusted state, with confidence or abstention, fallback and worst-case amplification defined. A cheap model that often escalates can cost more. Safety and permissions never depend on the chosen model.
- **Batching and deferral:** where latency contracts allow, keeping per-item identity, isolation, cancellation and partial failure.
- **Self-hosted inference:** connect tokens and outcomes to goodput, utilization, queueing, accelerator-hours, energy and idle or reserved cost; engine tuning belongs to ds-model-serving-inference-optimization.
- **Waste removal:** duplicate calls, uncontrolled retries, recursive tools, agent loops. Coordinate retry budgets across clients, SDKs and workflows; compute deterministic parts outside the model; profile retrieval fan-out and reranking instead of cutting evidence blindly.
