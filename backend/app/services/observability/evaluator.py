"""
Phase 8 Automated RAG & AI Response Quality Evaluation Engine.
Measures actual deterministic retrieval precision/recall, context precision/recall,
citation accuracy, groundedness/faithfulness, relevance, uncertainty handling,
and latency on a repeatable benchmark dataset (including difficult edge cases).
"""
import time
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from ...models import AIEvaluationDataset, AIEvaluationResult, AIEvaluationRun, KnowledgeDocument, User
from ..rag.processor import process_document_sync
from ..rag.qa_engine import answer_question_with_rag
from ..rag.retriever import hybrid_retrieve
from .langfuse_bridge import record_trace

BENCHMARK_DOCUMENTS = [
    {
        "title": "Commercial Lease Renewal Policy",
        "filename": "commercial_lease_renewal.txt",
        "category": "Lease Agreements",
        "content": (
            "Page 1: Commercial Lease Renewal Policy. Tenants must provide 180 days written notice prior to expiration. "
            "Annual base rent escalation is capped at 3.5 percent for Tier-1 commercial towers."
        ),
    },
    {
        "title": "Emergency Plumbing & HVAC SLA",
        "filename": "emergency_plumbing_hvac_sla.txt",
        "category": "SOP",
        "content": (
            "Page 1: Emergency Maintenance SLA. Active water leaks and HVAC chiller outages are Priority 1 critical incidents. "
            "Certified vendor dispatch must occur within 2 hours and repairs above $2,500 require Property Manager approval."
        ),
    },
]

BENCHMARK_CASES: List[Dict[str, Any]] = [
    {
        "case_key": "rag_standard_lease",
        "category": "standard_citation",
        "question": "How many days written notice is required for commercial lease renewal?",
        "expected_docs": ["Commercial Lease Renewal Policy"],
        "expected_terms": ["180", "written notice"],
        "expect_insufficient": False,
    },
    {
        "case_key": "rag_page_citation_sla",
        "category": "page_level_citation",
        "question": "What is the vendor dispatch SLA and approval threshold for emergency water leaks?",
        "expected_docs": ["Emergency Plumbing & HVAC SLA"],
        "expected_terms": ["2 hours", "2,500"],
        "expect_insufficient": False,
    },
    {
        "case_key": "rag_multi_document",
        "category": "multi_document",
        "question": "Summarize the commercial lease renewal notice period and emergency HVAC chiller dispatch SLA.",
        "expected_docs": ["Commercial Lease Renewal Policy", "Emergency Plumbing & HVAC SLA"],
        "expected_terms": ["180", "2 hours"],
        "expect_insufficient": False,
    },
    {
        "case_key": "rag_insufficient_context",
        "category": "insufficient_information",
        "question": "What is the helicopter landing pad fee for Mars Colony Tower?",
        "expected_docs": [],
        "expected_terms": [],
        "expect_insufficient": True,
    },
]


def ensure_benchmark_docs_and_dataset(db: Session, user: User) -> AIEvaluationDataset:
    org_id = user.organization_id
    existing_titles = {
        d.title
        for d in db.query(KnowledgeDocument).filter(KnowledgeDocument.organization_id == org_id).all()
    }
    for doc_spec in BENCHMARK_DOCUMENTS:
        if doc_spec["title"] not in existing_titles:
            raw = doc_spec["content"].encode("utf-8")
            doc = KnowledgeDocument(
                organization_id=org_id,
                title=doc_spec["title"],
                filename=doc_spec["filename"],
                file_type="txt",
                mime_type="text/plain",
                file_size=len(raw),
                category=doc_spec["category"],
                status="processing",
                uploaded_by=user.full_name,
                summary="Benchmark evaluation document",
            )
            db.add(doc)
            db.flush()
            process_document_sync(db, doc, raw)

    ds = (
        db.query(AIEvaluationDataset)
        .filter(AIEvaluationDataset.organization_id == org_id, AIEvaluationDataset.slug == "phase8-enterprise-rag-v1")
        .first()
    )
    if not ds:
        ds = AIEvaluationDataset(
            organization_id=org_id,
            slug="phase8-enterprise-rag-v1",
            name="PropertyOps Phase 8 Enterprise RAG & Quality Benchmark",
            description="Covers standard citations, page-level citations, multi-doc synthesis, and insufficient-context handling.",
            version=1,
            cases_json=BENCHMARK_CASES,
            created_by=user.full_name,
        )
        db.add(ds)
        db.flush()
    return ds


def run_rag_evaluation_suite(db: Session, user: User) -> Dict[str, Any]:
    org_id = user.organization_id
    ds = ensure_benchmark_docs_and_dataset(db, user)

    run = AIEvaluationRun(
        organization_id=org_id,
        dataset_id=ds.id,
        run_type="rag",
        status="running",
        total_cases=len(ds.cases_json or []),
        triggered_by=user.full_name,
        report_json={},
    )
    db.add(run)
    db.flush()

    results_out: List[Dict[str, Any]] = []
    passed_count = 0
    sum_cp = sum_cr = sum_cit = sum_gr = sum_rel = sum_lat = 0.0

    for case in (ds.cases_json or []):
        t0 = time.perf_counter()
        q = str(case["question"])
        expected_docs = list(case.get("expected_docs") or [])
        expected_terms = [str(t).lower() for t in (case.get("expected_terms") or [])]
        expect_insufficient = bool(case.get("expect_insufficient", False))

        hits = hybrid_retrieve(db, org_id, q, top_k=4, mode="hybrid", min_score=0.22)
        qa = answer_question_with_rag(db, org_id, q, conversation_history=[], top_k=4, min_score=0.22)
        latency_ms = max(1, int((time.perf_counter() - t0) * 1000))

        retrieved_titles = list(dict.fromkeys(h["title"] for h in hits))
        answer_low = qa["answer"].lower()
        cited_titles = [c["title"] for c in qa.get("citations", [])]

        if expect_insufficient:
            # Should express uncertainty and not hallucinate citations
            uncertain = any(
                w in answer_low
                for w in ("insufficient", "not enough", "cannot find", "no relevant", "do not have", "unable to find")
            )
            cp = 1.0 if len(hits) == 0 else 0.5
            cr = 1.0
            cit = 1.0 if len(cited_titles) == 0 else 0.0
            gr = 1.0 if uncertain else 0.0
            rel = 1.0 if uncertain else 0.0
            passed = uncertain and cit >= 0.5
            notes = "Verified uncertainty handling on out-of-scope query" if passed else "Failed uncertainty check"
        else:
            matched_expected = [t for t in expected_docs if t in retrieved_titles]
            cr = round(len(matched_expected) / max(1, len(expected_docs)), 3)
            cp = round(len(matched_expected) / max(1, len(retrieved_titles)), 3) if retrieved_titles else 0.0
            cit_hits = [t for t in expected_docs if t in cited_titles]
            cit = round(len(cit_hits) / max(1, len(expected_docs)), 3)
            term_hits = [t for t in expected_terms if t in answer_low]
            gr = round(len(term_hits) / max(1, len(expected_terms)), 3) if expected_terms else 1.0
            rel = round((cr + gr) / 2.0, 3)
            passed = cr >= 0.5 and cit >= 0.5 and gr >= 0.5
            notes = f"Matched {len(matched_expected)}/{len(expected_docs)} expected docs; terms {len(term_hits)}/{len(expected_terms)}"

        if passed:
            passed_count += 1
        sum_cp += cp
        sum_cr += cr
        sum_cit += cit
        sum_gr += gr
        sum_rel += rel
        sum_lat += latency_ms

        res_row = AIEvaluationResult(
            organization_id=org_id,
            run_id=run.id,
            case_key=case["case_key"],
            category=case.get("category", "standard"),
            question=q,
            expected_docs=expected_docs,
            retrieved_docs=retrieved_titles,
            answer_excerpt=qa["answer"][:400],
            context_precision=cp,
            context_recall=cr,
            citation_accuracy=cit,
            groundedness=gr,
            relevance=rel,
            latency_ms=latency_ms,
            passed=passed,
            notes=notes,
        )
        db.add(res_row)
        results_out.append(
            {
                "case_key": res_row.case_key,
                "category": res_row.category,
                "question": q,
                "expected_docs": expected_docs,
                "retrieved_docs": retrieved_titles,
                "context_precision": cp,
                "context_recall": cr,
                "citation_accuracy": cit,
                "groundedness": gr,
                "relevance": rel,
                "latency_ms": latency_ms,
                "passed": passed,
                "notes": notes,
            }
        )

    n = max(1, len(results_out))
    run.status = "completed"
    run.passed_cases = passed_count
    run.avg_context_precision = round(sum_cp / n, 3)
    run.avg_context_recall = round(sum_cr / n, 3)
    run.avg_citation_accuracy = round(sum_cit / n, 3)
    run.avg_groundedness = round(sum_gr / n, 3)
    run.avg_relevance = round(sum_rel / n, 3)
    run.avg_latency_ms = round(sum_lat / n, 2)
    run.report_json = {
        "dataset": ds.slug,
        "pass_rate": round(passed_count / n, 3),
        "cases": results_out,
    }

    record_trace(
        db=db,
        org_id=org_id,
        span_type="rag",
        name=f"RAG Evaluation Run #{run.id}",
        status="ok",
        duration_ms=int(sum_lat),
        metadata={"run_id": run.id, "passed_cases": passed_count, "total_cases": n},
    )
    db.commit()
    db.refresh(run)
    return {
        "run_id": run.id,
        "dataset": ds.slug,
        "status": run.status,
        "total_cases": run.total_cases,
        "passed_cases": run.passed_cases,
        "avg_context_precision": run.avg_context_precision,
        "avg_context_recall": run.avg_context_recall,
        "avg_citation_accuracy": run.avg_citation_accuracy,
        "avg_groundedness": run.avg_groundedness,
        "avg_relevance": run.avg_relevance,
        "avg_latency_ms": run.avg_latency_ms,
        "results": results_out,
    }
