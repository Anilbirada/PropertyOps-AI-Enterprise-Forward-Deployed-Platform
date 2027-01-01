"""
Repeatable Phase 5 Multi-Agent AI Evaluation Harness.
Measures actual Routing Accuracy, Task Completion Rate, Answer Groundedness,
Tool-Call Accuracy, Response Relevance, Execution Latency (ms), Token Consumption, and Failure Rate.
"""
import json
import os
import sys
import uuid
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.main import app

AGENT_EVAL_DATASET = [
    {
        "message": "What is our lease renewal notice period according to the policy manual?",
        "expected_agent": "knowledge-retrieval-agent",
        "expected_tool": "search_knowledge_base",
        "expected_terms": ["180 days"],
    },
    {
        "message": "Emergency water leak in the HVAC chiller plant at Apex Tower — please triage",
        "expected_agent": "maintenance-triage-agent",
        "expected_tool": "prepare_ticket_draft",
        "expected_terms": ["HVAC", "CRITICAL"],
    },
    {
        "message": "Generate an executive portfolio KPI report with occupancy and monthly revenue",
        "expected_agent": "reporting-agent",
        "expected_tool": "get_permitted_analytics",
        "expected_terms": ["Actual Database Metrics", "AI-Generated Interpretation"],
    },
    {
        "message": "Check which Salesforce CRM and SAP ERP integrations are available",
        "expected_agent": "integration-agent",
        "expected_tool": "check_integration_capabilities",
        "expected_terms": ["Integration Capability Assessment"],
    },
    {
        "message": "Hello, I have a general tenant welcome inquiry about my building",
        "expected_agent": "customer-support-agent",
        "expected_tool": "get_authorized_properties",
        "expected_terms": ["Customer Support Summary"],
    },
]


def run_agent_evaluation():
    with TestClient(app) as client:
        uid = uuid.uuid4().hex[:8]
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Agent Eval Runner",
                "email": f"ageval_{uid}@propertyops-eval.io",
                "password": "EvalPassword#2026",
                "role": "org_admin",
                "organization_name": f"AgentEvalOrg-{uid}",
            },
        )
        assert reg.status_code == 201, reg.text
        h = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        client.post(
            "/api/v1/knowledge/documents",
            headers=h,
            data={"title": "Lease Renewal Policy", "category": "Lease Agreements"},
            files={"file": ("lease.txt", b"Enterprise commercial lease renewal notice period is 180 days prior to expiration.", "text/plain")},
        )
        client.post(
            "/api/v1/properties",
            headers=h,
            json={"name": "Apex Tower", "code": "APX-01", "address": "10 Main St", "city": "NYC", "occupancy_rate": 95, "monthly_revenue": 400000},
        )

        routing_hits = 0
        completed = 0
        grounded_hits = 0
        tool_hits = 0
        relevance_hits = 0
        failures = 0
        latencies = []
        tokens = []
        details = []

        for case in AGENT_EVAL_DATASET:
            resp = client.post("/api/v1/agents/chat", headers=h, json={"message": case["message"]})
            assert resp.status_code == 200
            d = resp.json()

            if d["selected_agent"] == case["expected_agent"]:
                routing_hits += 1
            if d["status"] == "completed":
                completed += 1
            else:
                failures += 1

            invoked_tools = [tc["tool"] for tc in d["tool_calls"] if tc["status"] == "success"]
            if case["expected_tool"] in invoked_tools:
                tool_hits += 1

            # Groundedness: either citations present or verified DB/tool data used
            if d["citations"] or d["tool_calls"]:
                grounded_hits += 1

            if all(term.lower() in d["response"].lower() for term in case["expected_terms"]):
                relevance_hits += 1

            latencies.append(d["latency_ms"])
            tokens.append(d["usage"]["total_tokens"])
            details.append(
                {
                    "expected_agent": case["expected_agent"],
                    "actual_agent": d["selected_agent"],
                    "tools_called": invoked_tools,
                    "status": d["status"],
                    "latency_ms": d["latency_ms"],
                    "tokens": d["usage"]["total_tokens"],
                }
            )

        n = len(AGENT_EVAL_DATASET)
        summary = {
            "dataset_size": n,
            "routing_accuracy": round(routing_hits / n, 3),
            "task_completion_rate": round(completed / n, 3),
            "answer_groundedness": round(grounded_hits / n, 3),
            "tool_call_accuracy": round(tool_hits / n, 3),
            "response_relevance": round(relevance_hits / n, 3),
            "avg_latency_ms": round(sum(latencies) / n, 1),
            "avg_tokens": round(sum(tokens) / n, 1),
            "failure_rate": round(failures / n, 3),
            "details": details,
        }
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run_agent_evaluation()
