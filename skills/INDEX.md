# Skill index (71 skills; read this, not README.md, to pick a skill)

Every name below is a folder `skills/ds-<name>/`. Pick 1–2 skills, read only their `SKILL.md` (and `skills/_shared/BASELINE.md` once per session), and open a file under `references/` or `assets/` only when that SKILL.md step needs it. Gates G0–G7 are defined in `docs/END_TO_END_PROJECT_LIFECYCLE.md`; read the gate you are in, not the whole file.

## Plan and design (G0–G3)
- repository-assessment: map existing code, gaps vs accepted logic
- requirements-analysis: new request → requirements (backend, ML, RAG, agent)
- srs-gap-analysis-business-process-validation: audit SRS and business process before coding (G1)
- nonfunctional-requirements: measurable perf, availability, security, cost targets
- system-architecture: design components, boundaries and flows, or review a design
- api-contract-design: API, event, job, file schemas, errors, compatibility
- data-modeling: entities, schemas, invariants
- threat-modeling: trust boundaries, abuse cases
- capacity-scaling: demand forecasts, scale architecture, autoscaling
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
- resilience-engineering: timeouts, retries, degradation, chaos experiments
- frontend-quality: UI correctness, performance, accessibility, browser support
- technical-documentation: task-oriented docs

## Test
- test-implementation: write and run tests; modes unit, integration, contract, end-to-end, regression
- property-based-fuzz-testing · test-fixtures-data · test-quality-assessment · ux-product-acceptance
- load-stress-testing: expected load, or stress, spike and soak beyond it
- performance-engineering: profile a slowdown, or gate regressions with benchmarks

## Security and compliance
- application-security: secure code review or app and API security testing
- identity-access-security: authentication, sessions, authorization, tenant isolation
- secrets-cryptography · software-supply-chain-security · infrastructure-security
- privacy-data-protection · vulnerability-remediation · licensing-compliance-assessment

## Ship (G5–G6)
- build-packaging: packages, binaries and container images
- ci-cd-pipelines: CI gates for the candidate, CD promotion
- infrastructure-as-code
- production-readiness-review: release decision for an exact candidate (G5)
- release-execution: deploy, progressive rollout, rollback or roll forward
- smoke-release-verification · kubernetes-operations · versioning-compatibility

## Operate (G7)
- observability-slos: telemetry, SLOs and actionable alerts
- runbooks-operational-handover · incident-response-postmortems
- backup-disaster-recovery · cost-resource-optimization · product-analytics-experimentation

## ML and GenAI (only when the product has a model)
- ml-data-training: data and feature validation, reproducible training
- model-evaluation-release-gates
- model-serving-inference-optimization · prompt-structured-output-engineering · rag-engineering-evaluation
- agent-workflow-reliability · ai-security-adversarial-testing · token-context-inference-cost-control · ai-production-monitoring

## Recipes
- Small, well-specified fix: no skill needed, or debugging-root-cause-analysis alone.
- New service end to end: requirements-analysis → srs-gap-analysis-business-process-validation → system-architecture + api-contract-design → implementation-planning + test-strategy → project-setup (`new_service.py`) → production-coding-practices + test-implementation (unit) → code-review → ci-cd-pipelines → production-readiness-review. Load one skill per step, not all at once.
- Existing repo to production: repository-assessment → the gate it fails first.
- Any significant choice: log it with `skills/tools/log_decision.py new` (dated, appended to `decisions/DECISION_LOG.md`).

## Renamed skills (2026-12-18 merge)

| Old name | Now |
|---|---|
| ds-accessibility-verification | ds-frontend-quality (mode in its SKILL.md) |
| ds-application-api-security-testing | ds-application-security (mode in its SKILL.md) |
| ds-architecture-review | ds-system-architecture (mode in its SKILL.md) |
| ds-authentication-session-security | ds-identity-access-security (mode in its SKILL.md) |
| ds-authorization-tenant-isolation | ds-identity-access-security (mode in its SKILL.md) |
| ds-autoscaling | ds-capacity-scaling (mode in its SKILL.md) |
| ds-browser-device-compatibility | ds-frontend-quality (mode in its SKILL.md) |
| ds-capacity-planning | ds-capacity-scaling (mode in its SKILL.md) |
| ds-cd-pipeline-engineering | ds-ci-cd-pipelines (mode in its SKILL.md) |
| ds-ci-pipeline-engineering | ds-ci-cd-pipelines (mode in its SKILL.md) |
| ds-containerization | ds-build-packaging (mode in its SKILL.md) |
| ds-contract-testing | ds-test-implementation (mode in its SKILL.md) |
| ds-deployment-execution | ds-release-execution (mode in its SKILL.md) |
| ds-end-to-end-testing | ds-test-implementation (mode in its SKILL.md) |
| ds-fault-injection-chaos-testing | ds-resilience-engineering (mode in its SKILL.md) |
| ds-frontend-engineering-quality | ds-frontend-quality (mode in its SKILL.md) |
| ds-integration-testing | ds-test-implementation (mode in its SKILL.md) |
| ds-load-testing | ds-load-stress-testing (mode in its SKILL.md) |
| ds-ml-data-feature-validation | ds-ml-data-training (mode in its SKILL.md) |
| ds-observability | ds-observability-slos (mode in its SKILL.md) |
| ds-performance-profiling | ds-performance-engineering (mode in its SKILL.md) |
| ds-performance-regression-benchmarking | ds-performance-engineering (mode in its SKILL.md) |
| ds-progressive-delivery | ds-release-execution (mode in its SKILL.md) |
| ds-regression-testing | ds-test-implementation (mode in its SKILL.md) |
| ds-rollback-release-recovery | ds-release-execution (mode in its SKILL.md) |
| ds-scalability-architecture | ds-capacity-scaling (mode in its SKILL.md) |
| ds-secure-code-review | ds-application-security (mode in its SKILL.md) |
| ds-slos-alerting | ds-observability-slos (mode in its SKILL.md) |
| ds-stress-spike-soak-testing | ds-load-stress-testing (mode in its SKILL.md) |
| ds-training-experiment-reproducibility | ds-ml-data-training (mode in its SKILL.md) |
| ds-unit-test-creation | ds-test-implementation (mode in its SKILL.md) |
