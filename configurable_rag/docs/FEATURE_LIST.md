# Implemented features — simple list

1. YAML configuration: optional features stay off unless enabled.
2. Separate files for model settings, metadata rules, SQL templates, prompts and output schemas.
3. Search databases: Elasticsearch, Qdrant, PostgreSQL/pgvector, MariaDB and SQLite.
4. Retrieval: keyword, vector and hybrid search.
5. Metadata filters: field types, AND/OR rules, mandatory filters and tenant separation.
6. Documents: text, Markdown, PDF, Word, PowerPoint, Excel, CSV, HTML, PNG and JPG, sent as a path, base64, link, text or upload.
7. Extraction: pypdf, pdfplumber, PDFium, Docling, RapidOCR, Tesseract, local vision models and AI models with your own prompt.
8. Page-level extraction routing: try the next configured extractor when text quality is low.
9. Splitting: automatic, equal length, sentence, paragraph, heading, page, own mark, token, semantic or none, for each document.
10. Reranking and parent-section/document expansion.
11. Up to three more searches in other words when too few suitable chunks are found.
12. Retrieved-chunk scoring: reranker, similarity, LLM-based, keyword score, linear, sigmoid and registered custom methods.
13. LLM answer generation with source citations and document/page provenance.
14. Answer scoring: claim support, completeness, relevance to the question, LLM rubric, citation coverage and custom methods.
15. Writing the answer again, up to three times and with a stronger model if you like, when its quality is low.
    An answer that reaches its length limit is shown with a note, withheld or left as it is.
16. Model retries and availability fallback through LiteLLM.
17. Multiple model deployments, routing strategies and cooldowns.
18. Guardrails: pattern blocking/redaction, hiding personal data, topic, injection and content checks, your own rules, editable prompts and optional LiteLLM Proxy policies.
19. Live data through approved, parameterized, read-only SQL queries.
20. Optional model routing between document retrieval and approved SQL tools.
21. Batch ingestion from JSONL files with per-document metadata.
22. Database-to-index sync: snapshots, incremental watermarks, checkpoints and deletion handling.
23. Structured answers validated against a supplied JSON schema.
24. Dataset evaluation: built-in metrics and optional Ragas.
25. Python SDK, command-line interface and optional authenticated FastAPI service.
26. Document replacement/deletion, structured logs, request traces and call/time limits.
27. Installable wheel, container recipe, examples, unit tests and opt-in live integration tests.

28. Question planning: split questions into requirements and select approved sources/tools.
29. Pre-answer evidence checking for missing information, conflicts and planner omissions.
30. Bounded targeted follow-up retrieval, with clarification or abstention when needed.

31. Retrieved-text compression using validated original passages, with original evidence retained.
32. Tool-result compression using complete selected rows and preserved provenance.
33. Persistent scoped sessions, follow-up question resolution and optional rolling summaries.
34. Document freshness and authority selection within retrieved candidates.
35. Bounded API workers, client reuse and overload responses.
36. Persistent answer metrics: latency, usage, errors, escalations and abstentions.
37. Human feedback, explicit reviewer approval and evaluation-dataset export.
38. Evaluation quality gates, expected answer statuses and a real-data integration runner.
39. Answers from SQL alone, or from a few files turned into Markdown, without search database or ingestion.
40. SQL written by the AI by your rules, for listed tables and columns only, instead of or next to approved queries.
41. Guardrails on the question, after retrieval, on the answer, or none, for all rules or for each one.
42. One settings file for each part, with passwords and keys kept apart in `.env`.
43. Lists of people who may see a document, checked before every search, with an optional record number such as an RFQ id.
44. The fewest tokens a PDF page needs before OCR reads it again, chosen by the user.
45. Question routes: SQL only, documents, the AI model's own knowledge, or your own, with a separate model for the router.
46. A separate model for the planner, which can run for difficult questions only.
47. Step-by-step lookup: the planner uses the result of one lookup in the next, up to a limit chosen by the user.
48. A chat page to try the package on your own computer, with sources, route and steps.
49. Answers that appear while they are made, without showing what a check would hide.

The core has two direct dependencies: Pydantic and PyYAML. Other libraries are installed only for selected features.
Confidence scores are quality signals, not guarantees of correctness. Custom scoring functions are registered in Python
and selected by name in YAML. Proxy-specific guardrails require a deployed, configured LiteLLM Proxy.

Implementation is complete for this scope. Live-service validation status is recorded separately in VALIDATION.md.
