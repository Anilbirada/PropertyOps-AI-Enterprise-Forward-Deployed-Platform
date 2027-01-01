"""
Real Phase 4 AI Evaluation Harness for PropertyOps AI Enterprise RAG.
Runs representative business questions against a controlled isolated tenant corpus
and measures actual Retrieval Precision@3, Recall@3, Citation Correctness,
Answer Groundedness, Answer Relevance, Response Latency (ms), and Token Consumption.
"""
import json
import os
import sys
import uuid
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.main import app

EVAL_DOCUMENTS = [
    (
        "Enterprise Maintenance SLA Policy",
        "sla_policy.txt",
        "SOP & Operations",
        "Critical HVAC chiller failures and active water leaks require a 4-hour on-site response SLA. "
        "High priority elevator faults require an 8-hour SLA. Repairs exceeding $2,500 require Approval Centre sign-off.",
    ),
    (
        "Commercial Lease Renewal Guidelines",
        "lease_guidelines.txt",
        "Lease Agreements",
        "Enterprise commercial tenants must deliver written lease renewal notice at least 180 days before lease expiration. "
        "Annual rent escalation defaults to 3.25% or CPI-U, capped at 4.5% for Platinum accounts.",
    ),
    (
        "Solar Microgrid & LEED Compliance",
        "solar_compliance.txt",
        "Compliance",
        "LEED Platinum towers must calibrate chilled water differential pressure sensors every 90 days and replace MERV-14 filters semi-annually.",
    ),
]

EVAL_DATASET = [
    {
        "question": "What is the on-site response SLA for critical HVAC chiller failures?",
        "expected_doc": "Enterprise Maintenance SLA Policy",
        "expected_terms": ["4-hour", "HVAC"],
        "expect_grounded": True,
    },
    {
        "question": "What repair spend amount requires Approval Centre sign-off?",
        "expected_doc": "Enterprise Maintenance SLA Policy",
        "expected_terms": ["2,500", "Approval Centre"],
        "expect_grounded": True,
    },
    {
        "question": "How many days in advance must commercial tenants submit written lease renewal notice?",
        "expected_doc": "Commercial Lease Renewal Guidelines",
        "expected_terms": ["180 days", "renewal"],
        "expect_grounded": True,
    },
    {
        "question": "What is the annual rent escalation cap for Platinum accounts?",
        "expected_doc": "Commercial Lease Renewal Guidelines",
        "expected_terms": ["4.5%", "3.25%"],
        "expect_grounded": True,
    },
    {
        "question": "How often must LEED Platinum towers calibrate chilled water sensors and replace MERV-14 filters?",
        "expected_doc": "Solar Microgrid & LEED Compliance",
        "expected_terms": ["90 days", "MERV-14"],
        "expect_grounded": True,
    },
    {
        "question": "What is the cryptocurrency staking policy for Mars lunar habitats?",
        "expected_doc": None,
        "expected_terms": ["Insufficient Context"],
        "expect_grounded": False,
    },
]


def run_evaluation():
    with TestClient(app) as client:
        uid = uuid.uuid4().hex[:8]
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Eval Runner",
                "email": f"eval_{uid}@propertyops-eval.io",
                "password": "EvalPassword#2026",
                "role": "org_admin",
                "organization_name": f"EvalOrg-{uid}",
            },
        )
        assert reg.status_code == 201, reg.text
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        for title, fname, cat, text in EVAL_DOCUMENTS:
            r = client.post(
                "/api/v1/knowledge/documents",
                headers=headers,
                data={"title": title, "category": cat},
                files={"file": (fname, text.encode("utf-8"), "text/plain")},
            )
            assert r.status_code == 201, r.text

        precision_scores = []
        recall_scores = []
        citation_correct = 0
        grounded_correct = 0
        relevance_correct = 0
        latencies = []
        tokens_list = []
        rows = []

        for case in EVAL_DATASET:
            resp = client.post("/api/v1/ai/chat", headers=headers, json={"message": case["question"]})
            assert resp.status_code == 200
            data = resp.json()
            reply = data["reply"]
            cits = reply["citations"]
            cited_titles = [c["title"] for c in cits]

            if case["expected_doc"]:
                hits = sum(1 for t in cited_titles if t == case["expected_doc"])
                p_at_k = hits / len(cited_titles) if cited_titles else 0.0
                r_at_k = 1.0 if case["expected_doc"] in cited_titles else 0.0
                precision_scores.append(p_at_k)
                recall_scores.append(r_at_k)
                if cited_titles and cited_titles[0] == case["expected_doc"]:
                    citation_correct += 1
            else:
                if not cited_titles:
                    citation_correct += 1

            if data["grounded"] == case["expect_grounded"]:
                grounded_correct += 1

            ans_lower = reply["content"].lower()
            if all(term.lower() in ans_lower for term in case["expected_terms"]):
                relevance_correct += 1

            latencies.append(reply["latency_ms"])
            tokens_list.append(reply["total_tokens"])
            rows.append(
                {
                    "question": case["question"],
                    "expected_doc": case["expected_doc"],
                    "top_cited": cited_titles[0] if cited_titles else None,
                    "grounded": data["grounded"],
                    "latency_ms": reply["latency_ms"],
                    "total_tokens": reply["total_tokens"],
                }
            )

        summary = {
            "dataset_size": len(EVAL_DATASET),
            "retrieval_precision_at_k": round(sum(precision_scores) / len(precision_scores), 3),
            "retrieval_recall_at_k": round(sum(recall_scores) / len(recall_scores), 3),
            "citation_correctness": round(citation_correct / len(EVAL_DATASET), 3),
            "answer_groundedness": round(grounded_correct / len(EVAL_DATASET), 3),
            "answer_relevance": round(relevance_correct / len(EVAL_DATASET), 3),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1),
            "avg_total_tokens": round(sum(tokens_list) / len(tokens_list), 1),
            "details": rows,
        }
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run_evaluation()
