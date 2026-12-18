# Skill index (read this, not README.md, to pick a skill)

Every name below is a folder `skills/ds-<name>/`. Pick 1–2 skills, read only their `SKILL.md`, and open a file under `references/` or `assets/` only when that SKILL.md step needs it. Gates G0–G7 are defined in `docs/END_TO_END_PROJECT_LIFECYCLE.md`; read the gate you are in, not the whole file.

## Plan and design (G0–G3)
- repository-assessment: map existing code, gaps vs accepted logic
- requirements-analysis: new request → requirements (backend, ML, RAG, agent)
- srs-gap-analysis-business-process-validation: audit SRS and business process before coding (G1)
- nonfunctional-requirements: measurable perf, availability, security, cost targets
- system-architecture: components, boundaries, flows, alternatives
- api-contract-design: API, event, job, file schemas, errors, compatibility
- architecture-review: risk review of an existing design
- data-modeling: entities, schemas, invariants
- threat-modeling: trust boundaries, abuse cases
- scalability-architecture: state-aware scale design
- capacity-planning: demand and resource forecasts
- implementation-planning: ordered slices with rule traceability (G3)
- test-strategy: risk-based test plan and required gates (G3)
- project-setup: package, tooling, CI scaffold (G3); for a new service also run `skills/tools/new_service.py`
- legacy-modernization: incremental migration off a legacy system
- service-decommissioning: retire a service and its data

## Build (G4)
- production-coding-practices: implement accepted behavior
- code-review: review a diff
- refactoring: restructure without behavior change
- debugging-root-cause-analysis: reproduce, find cause, fix, guard
- async-concurrency-correctness: tasks, cancellation, races
- error-handling-resource-cleanup: error contracts, resource lifetimes
- configuration-management: typed settings, precedence, secrets redaction
- dependency-management: manifests, locks, compatibility
- idempotency-workflow-recovery: retry-safe multi-step workflows
- transactions-consistency: atomicity, isolation, concurrent writes
- database-migrations: schema and data evolution
- query-optimization: slow queries, indexes
- cache-engineering: caching, staleness, invalidation
- messaging-background-jobs: queues, workers, delivery semantics
- data-pipeline-reliability: batch and stream pipelines
- rate-limiting-backpressure: overload control
- resilience-engineering: timeouts, retries, degradation
- frontend-engineering-quality: UI correctness and performance
- technical-documentation: task-oriented docs

## Test
- unit-test-creation · integration-testing · contract-testing · end-to-end-testing · regression-testing
- property-based-fuzz-testing · test-fixtures-data · test-quality-assessment
- load-testing · stress-spike-soak-testing · performance-profiling · performance-regression-benchmarking
- fault-injection-chaos-testing · accessibility-verification · browser-device-compatibility · ux-product-acceptance

## Security and compliance
- secure-code-review · authentication-session-security · authorization-tenant-isolation · application-api-security-testing
- secrets-cryptography · software-supply-chain-security · infrastructure-security
- privacy-data-protection · vulnerability-remediation · licensing-compliance-assessment

## Ship (G5–G6)
- build-packaging · containerization · infrastructure-as-code · ci-pipeline-engineering · cd-pipeline-engineering
- production-readiness-review: release decision for an exact candidate (G5)
- smoke-release-verification · deployment-execution · kubernetes-operations · progressive-delivery
- rollback-release-recovery · versioning-compatibility · autoscaling

## Operate (G7)
- observability · slos-alerting · runbooks-operational-handover · incident-response-postmortems
- backup-disaster-recovery · cost-resource-optimization · product-analytics-experimentation

## ML and GenAI (only when the product has a model)
- ml-data-feature-validation · training-experiment-reproducibility · model-evaluation-release-gates
- model-serving-inference-optimization · prompt-structured-output-engineering · rag-engineering-evaluation
- agent-workflow-reliability · ai-security-adversarial-testing · token-context-inference-cost-control · ai-production-monitoring

## Recipes
- Small, well-specified fix: no skill needed, or debugging-root-cause-analysis alone.
- New service end to end: requirements-analysis → srs-gap-analysis-business-process-validation → system-architecture + api-contract-design → implementation-planning + test-strategy → project-setup (`new_service.py`) → production-coding-practices + unit-test-creation → code-review → ci-pipeline-engineering → production-readiness-review. Load one skill per step, not all at once.
- Existing repo to production: repository-assessment → the gate it fails first.
- Any significant choice: log it with `skills/tools/log_decision.py new` (dated, appended to `decisions/DECISION_LOG.md`).
