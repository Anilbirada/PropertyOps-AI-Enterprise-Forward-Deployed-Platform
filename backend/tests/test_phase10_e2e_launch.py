"""
Phase 10 End-to-End System Integration, All 5 Business Workflows, Onboarding,
Controlled Internal Pilot, Feedback, and Final Multi-Tenant Security Test Suite.
"""
import os
import sys
import uuid
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register(client: TestClient, role: str = "org_admin", org_name: str | None = None):
    uid = uuid.uuid4().hex[:8]
    r = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"P10 {role} {uid}",
            "email": f"p10_{role}_{uid}@propertyops-p10.io",
            "password": "LaunchReady#2026",
            "role": role,
            "organization_name": org_name or f"PilotOrg-{uid}",
        },
    )
    assert r.status_code == 201, r.text
    d = r.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


def _add_member(client: TestClient, admin_headers: dict, role: str):
    uid = uuid.uuid4().hex[:8]
    email = f"p10_member_{role}_{uid}@propertyops-p10.io"
    r = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "full_name": f"Pilot {role} {uid}",
            "email": email,
            "password": "LaunchReady#2026",
            "role": role,
            "department": "Operations",
        },
    )
    assert r.status_code == 201, r.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "LaunchReady#2026"})
    assert login.status_code == 200
    d = login.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


def test_01_onboarding_internal_pilot_and_feedback(client: TestClient):
    org = _register(client, role="org_admin")
    other_org = _register(client, role="org_admin")
    h = org["headers"]

    # Initial onboarding status before pilot seed
    st_before = client.get("/api/v1/onboarding/status", headers=h)
    assert st_before.status_code == 200
    assert st_before.json()["total_steps"] == 7

    # Initialize controlled internal pilot (sandbox connectors)
    seed = client.post("/api/v1/onboarding/pilot-seed", headers=h)
    assert seed.status_code == 201, seed.text
    assert seed.json()["internal_pilot"] is True
    assert seed.json()["simulated_integrations"] is True

    # Onboarding progress should now be 100%
    st_after = client.get("/api/v1/onboarding/status", headers=h)
    assert st_after.status_code == 200
    assert st_after.json()["progress_pct"] == 100.0

    # Submit pilot UAT feedback
    fb = client.post(
        "/api/v1/onboarding/feedback",
        headers=h,
        json={
            "ease_of_use": 5,
            "ai_usefulness": 4,
            "retrieval_quality": 5,
            "workflow_effectiveness": 4,
            "integration_reliability": 4,
            "performance_rating": 5,
            "issues_reported": "None in core E2E flows",
            "improvement_suggestions": "Connect live SMTP/WhatsApp credentials in production",
        },
    )
    assert fb.status_code == 201

    # Tenant isolation: other_org cannot see org's feedback
    assert len(client.get("/api/v1/onboarding/feedback", headers=h).json()["feedback"]) == 1
    assert len(client.get("/api/v1/onboarding/feedback", headers=other_org["headers"]).json()["feedback"]) == 0


def test_02_all_five_end_to_end_business_workflows(client: TestClient):
    admin_1 = _register(client, role="org_admin")
    admin_2 = _add_member(client, admin_1["headers"], role="org_admin")
    h1, h2 = admin_1["headers"], admin_2["headers"]

    # Provision pilot org (property, customer, ticket, indexed SLA handbook, sandbox integrations)
    assert client.post("/api/v1/onboarding/pilot-seed", headers=h1).status_code == 201

    # --- WORKFLOW 1: Customer Maintenance Request (Triage -> RAG -> Approval -> ERP Sandbox -> Resume) ---
    wf1_graph = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Maintenance Intake", "config": {"required_fields": ["message"]}},
            {"id": "n_triage", "type": "ai_agent", "label": "Maintenance Triage AI", "config": {"agent_slug": "maintenance-triage-agent", "prompt_template": "{{input.message}}"}},
            {"id": "n_rag", "type": "rag_retrieval", "label": "Retrieve SLA Handbook", "config": {"query_template": "vendor dispatch approval threshold", "top_k": 2}},
            {
                "id": "n_appr",
                "type": "approval_required",
                "label": "Manager Approval Gate",
                "config": {
                    "title": "Approve Chiller Emergency Work Order",
                    "reason": "Repair exceeds $2,500 SLA threshold",
                    "category": "maintenance_work_orders",
                    "risk_level": "high",
                    "integration_slug": "erp",
                    "operation": "create_work_order",
                },
            },
            {"id": "n_end", "type": "end", "label": "Complete", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "n_in", "target": "n_triage", "label": "default"},
            {"id": "e2", "source": "n_triage", "target": "n_rag", "label": "default"},
            {"id": "e3", "source": "n_rag", "target": "n_appr", "label": "default"},
            {"id": "e4", "source": "n_appr", "target": "n_end", "label": "default"},
        ],
    }
    wf1_id = client.post(
        "/api/v1/workflows",
        headers=h1,
        json={"name": "E2E WF1 Maintenance", "trigger_type": "ticket_created", "requires_approval": True, "graph_json": wf1_graph},
    ).json()["id"]
    wf1_ex = client.post(
        f"/api/v1/workflows/{wf1_id}/execute",
        headers=h2,
        json={"input_data": {"message": "Emergency water leak at Harbor View Pilot Tower, cost $3400", "estimated_cost": 3400}},
    ).json()
    assert wf1_ex["status"] == "awaiting_approval"
    wf1_appr = client.post(
        f"/api/v1/approvals/{wf1_ex['approval_id']}/approve",
        headers=h1,
        json={"notes": "Approved emergency ERP dispatch"},
    ).json()
    assert wf1_appr["status"] == "approved" and wf1_appr["workflow_resumed"] is True
    assert wf1_appr["external_operation_id"].startswith("SBX-ERP-")

    # --- WORKFLOW 2: Enterprise Document Intelligence (Upload -> Extract -> Embed -> RAG Q&A -> Eval) ---
    up = client.post(
        "/api/v1/knowledge/documents",
        headers=h1,
        data={"title": "Commercial Roof Warranty", "category": "Policies"},
        files={"file": ("roof.txt", b"Page 1: Commercial roof warranty covers storm damage for 15 years with $1000 deductible.", "text/plain")},
    )
    assert up.status_code in (200, 201)
    rag_ans = client.post(
        "/api/v1/ai/chat",
        headers=h1,
        json={"message": "How many years does the commercial roof warranty cover?"},
    )
    assert rag_ans.status_code == 200
    rag_payload = rag_ans.json()
    rag_text = str(rag_payload.get("answer") or rag_payload.get("response") or rag_payload.get("message", {}).get("content") or rag_payload)
    assert "15" in rag_text or "warranty" in rag_text.lower()
    ev = client.post("/api/v1/observability/evaluations/run", headers=h1)
    assert ev.status_code == 200 and ev.json()["passed_cases"] >= 3

    # --- WORKFLOW 3: AI Customer Support (Supervisor -> Agent -> Citations -> History) ---
    sup = client.post(
        "/api/v1/agents/chat",
        headers=h1,
        json={"message": "What is the vendor dispatch SLA for emergency water leaks?"},
    )
    assert sup.status_code == 200
    assert sup.json()["status"] == "completed"
    assert len(sup.json()["steps"]) >= 3

    # --- WORKFLOW 4: Business Reporting (RBAC -> Reporting Agent -> Metrics -> Usage Recorded) ---
    rep = client.post(
        "/api/v1/agents/chat",
        headers=h1,
        json={"message": "Generate executive business report of occupancy, revenue, and open tickets"},
    )
    assert rep.status_code == 200
    assert rep.json()["selected_agent"] == "reporting-agent"
    assert rep.json()["usage"]["total_tokens"] >= 0

    # --- WORKFLOW 5: Integration & Approval (Proposed External Op -> Approve -> Sandbox Connector -> Audit) ---
    appr5 = client.post(
        "/api/v1/approvals",
        headers=h2,
        json={
            "title": "Send Approved Tenant Advisory Email",
            "category": "customer_communications",
            "risk_level": "low",
            "proposed_action": {"integration_slug": "email", "operation": "send_email", "payload": {"to": "tenant@harbor.io"}},
        },
    ).json()
    ok5 = client.post(f"/api/v1/approvals/{appr5['id']}/approve", headers=h1, json={"notes": "Cleared for dispatch"})
    assert ok5.status_code == 200 and ok5.json()["execution_verified"] is True
    assert ok5.json()["external_operation_id"].startswith("SBX-EMAIL-")

    # Verify audit & observability recorded across all 5 workflows
    audits = client.get("/api/v1/admin/audit-logs", headers=h1)
    assert audits.status_code == 200
    assert len(audits.json()) >= 5
    ov = client.get("/api/v1/observability/overview", headers=h1)
    assert ov.status_code == 200 and ov.json()["total_traces"] >= 2
