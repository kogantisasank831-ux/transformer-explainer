# Implementation audit

Review date: 29 September 2026. Reviewed package: configurable-rag 0.4.0.

## Verdict

The discussed capability groups have implementation paths in the package. **A blanket claim that every
integration is production-verified would be incorrect.** The reviewed scope includes selectable databases,
YAML-driven ingestion/retrieval/models, live SQL, quality controls, intelligent retrieval, summaries,
sessions and the agreed operational additions. Some broad phrases have narrower implementations, listed below.

A fresh full regression run passed **177 tests**, with **16 live-integration cases skipped** for absent
service/model/data configuration. The code audit checked configuration, execution paths, adapters, guards,
state management, API/CLI wiring and tests. It is a requirements and implementation review, not a security
certification, benchmark or proof of model correctness. Runtime code was not changed during this documentation review.

## Requirement coverage

Paths below are under `src/configurable_rag/`. “Implemented” means a concrete configured execution path exists;
validation varies between local real components and scripted model/service fixtures.

| Requested capability | Status | Implementation and boundary |
|---|---|---|
| Optional YAML features and external configuration files | Implemented | `config.py`; absent/disabled features stay off; strict validation; only supported file references |
| Replaceable vector/search database | Implemented | `adapters/`; SQLite, Qdrant, Elasticsearch 8.x, PostgreSQL/pgvector |
| Keyword, vector and hybrid retrieval | Implemented | Adapter `search` methods; hybrid rank fusion; no universal score scale |
| Typed metadata filters and mandatory rules | Implemented | `filters.py`, `config.py`; declared fields/operators, nested groups, trusted scope |
| Different file extractors including PDF models | Implemented for supported set | `ingestion.py`, `pdf_extraction.py`; TXT/MD, Docling formats, native/OCR/local/remote vision paths |
| Different chunking strategies | Implemented | `ingestion.py`; recursive, structure, token, semantic |
| Reranking and parent context | Implemented | `pipeline.py`; local CrossEncoder, section/document expansion with scope/version bounds |
| Chunk confidence or relevance scoring | Implemented | `scoring.py`; raw, linear, sigmoid, LLM and registered custom functions |
| Answer generation and citations | Implemented | `pipeline.py`; grounded prompt and source-ID checks, optional JSON schema |
| Answer confidence and escalation | Implemented | `pipeline.py`, `scoring.py`; claim support/completeness, rubric, heuristics/custom, bounded stronger-model retry |
| LiteLLM SDK model access and routing | Implemented | `models.py`; Router, deployment pools, four strategies, optional Redis configuration |
| Availability retry and fallback | Implemented | `models.py`; application-controlled loops through LiteLLM, shared budget; no embedding-space fallback |
| Guardrails with few libraries | Implemented with boundary | `guardrails.py`; regex and LLM/local classifiers; Proxy-specific policies require a deployed Proxy |
| Live database queries | Implemented with boundary | `live.py`; approved parameterized SELECT templates; no arbitrary natural-language-to-SQL |
| Bulk files and database ingestion | Implemented | `batch.py`; JSONL manifests, snapshots, incremental watermarks, tombstones; no automatic pagination/scheduler |
| CLI, Python SDK and FastAPI | Implemented | `cli.py`, `pipeline.py`, `api.py`; shared core, authenticated optional HTTP routes |
| Question planning and source/tool selection | Implemented | `intelligence.py`; validates plans and tool arguments before execution |
| Evidence checking and targeted retrieval | Implemented | `intelligence.py`; bounded document searches, clarification or abstention; no follow-up SQL generation |
| Retrieved-text summarisation | Implemented as extractive compression | `summarisation.py`; validated exact passages, originals returned separately |
| Tool-result summarisation | Implemented as row selection | `summarisation.py`; complete selected rows and provenance; no arithmetic or prose execution-history summary |
| Session context and rolling summaries | Implemented | `summarisation.py`, `tracking.py`; scoped persistent history, question resolution, TTL and leases |
| Freshness and source authority | Implemented within candidates | `freshness.py`; metadata dates and ordered authorities; does not find the newest version globally |
| API concurrency and client reuse | Implemented per process | `runtime.py`, `api.py`; bounded workers, 429 overload, worker-owned reused clients |
| Audit trail and usage | Implemented for every operation | `tracking.py`, `pipeline.py`; latency, status, reported usage, failures, tools and escalation; no dashboard/cost estimation |
| Feedback and evaluation improvement | Implemented | `tracking.py`, CLI/API; reviewed corrections exported; does not train/update models automatically |
| Real-data evaluation and quality gates | Harness implemented; real run pending | `evaluation.py`, integration runner; needs user-provided reviewed data and services |
| Tests, packaging and container recipe | Implemented; deployment pending | pytest, wheel/sdist, `Containerfile`; live server/container/load validation still required |

## What the broad requests do not mean in this version

1. **LiteLLM SDK is not full Proxy feature parity.** Our guardrail checks can use an LLM through the SDK. Proxy policy
   execution and integrations still require that separately configured service. Routing exists, while fallback and
   escalation policy is explicitly implemented in our package to preserve budgets and guardrail behavior.
2. **Summarisation has three different meanings.** Documents use original passages; tool outputs use complete original
   rows; older conversations use generated rolling summaries. There is no generic map-reduce/refine document-summary
   service or prose summary of every tool call. Those broader modes were not part of the approved first implementation.
3. **Confidence is not a calibrated probability.** Claim assessment depends on the judge and its coverage; citation
   presence alone does not establish truth. Raw database scores are not interchangeable.
4. **Freshness is candidate-level.** A newer authoritative document omitted from the retrieved candidates is not found
   automatically by a global latest-version lookup. Document replacement and sync remain important.
5. **Sessions do not supply verified evidence.** They resolve context before fresh retrieval. Summaries can lose
   information. Very large messages/history can be trimmed and marked; TTL cleanup is activity-driven.
6. **The API is scoped to its configured principal.** A shared API key maps to fixed trusted scope. Dynamic per-user
   authentication, a distributed admission controller and a distributed session backend are not included.
7. **Monitoring has a defined scope.** It persists `ask` metrics. Standalone retrieval/tool requests and admission
   rejections are not included; missing provider usage is not estimated. Feedback separately persists question text.
8. **Custom functions still require trusted code.** YAML selects a registered scorer; it cannot invent/import arbitrary
   functions. Registration is available on the Python `Rag` constructor.

## Executed validation

- The full suite was rerun during this review: 177 passed, 16 skipped, 7 non-failing warnings.
- Local real components include SQLite ingestion/live SQL/state, embedded Qdrant, the LiteLLM Router against a local
  HTTP fixture, native PDF/PDFium processing and pinned Ragas metric code.
- Model decisions, generated answers, summaries, semantic judgement and several remote operations are exercised with
  scripted responses. They test orchestration and validation, not semantic quality on production inputs.
- New scenario YAML files are structurally validated with the actual loader. A no-model scenario is executed locally.
- Package builds and installed-wheel smoke checks were completed for version 0.4; final documentation is included in
  the refreshed source distribution/archive. Full validation details and historical runs are in `VALIDATION.md`.

## Still needed before deployment signoff

| Check | Current state |
|---|---|
| Elasticsearch, pgvector/PostgreSQL, MySQL/MariaDB and Qdrant server | Integration tests prepared; real endpoints not exercised here |
| Actual generation, embeddings, guardrails and remote vision | Need chosen model endpoints and keys |
| Docling OCR/VLM and local embedding/reranking/tokenizer models | Need model assets and runtime validation |
| Reviewed production question set | Needs user data; supplied fixtures are synthetic |
| Real-model summary retention and multi-turn correctness | Hosted context integration case prepared; not run here |
| LiteLLM Proxy policy blocking and Redis routing | Require configured services; not verified here |
| Container startup and workload capacity | Recipe available; Podman/Docker execution and load testing not performed |

No streaming, cross-request response cache, arbitrary SQL generator, scheduler, model training or additional
agent framework is claimed. Caching was explicitly deferred in the earlier discussion. These are future choices,
not hidden prerequisites for the implemented local workflows.
