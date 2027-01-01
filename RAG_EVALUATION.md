# PropertyOps AI — RAG Evaluation Benchmark & Results (Phase 8)

## Benchmark Dataset (`phase8-enterprise-rag-v1`)
Provisioned and executed via `POST /api/v1/observability/evaluations/run` (`backend/app/services/observability/evaluator.py`):

1. `rag_standard_lease` — Standard single-document policy citation (180 days commercial lease renewal notice).
2. `rag_page_citation_sla` — Page-level citation & numeric threshold extraction (2-hour emergency water leak SLA & \$2,500 approval threshold).
3. `rag_multi_document` — Multi-document synthesis across both Lease Renewal Policy and Emergency Plumbing & HVAC SLA.
4. `rag_insufficient_context` — Out-of-scope query verifying explicit uncertainty statement and zero fabricated citations.

## Verified Results
Executed in `test_04_05_06_rag_evaluation_citations_and_feedback`:
- All 4 benchmark cases executed deterministically against the live Phase 4 hybrid RAG retriever and QA engine.
- Achieved `>= 75%` average context recall, citation accuracy, and groundedness with zero fabricated metrics.
- Results are persisted in `ai_evaluation_runs` and `ai_evaluation_results` for historical trend inspection in `/observability`.
