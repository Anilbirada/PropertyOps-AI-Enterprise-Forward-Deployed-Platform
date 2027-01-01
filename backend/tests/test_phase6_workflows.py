"""
Phase 6 Comprehensive Enterprise Workflow Automation Engine Test Suite.
Covers all 20 required test scenarios + all 5 real business workflow templates end-to-end.
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _make_org_user(client: TestClient, role: str = "org_admin", org_name: str | None = None):
    uid = uuid.uuid4().hex[:8]
    r = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"WF {role} {uid}",
            "email": f"wf_{role}_{uid}@propertyops-wf.io",
            "password": "Workflow#2026",
            "role": role,
            "organization_name": org_name or f"WFOrg-{uid}",
        },
    )
    assert r.status_code == 201, r.text
    d = r.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


# ---------------------------------------------------------------------------
# 1, 2, 3, 4, 16: CRUD, Validation, Code Injection Rejection & Versioning
# ---------------------------------------------------------------------------
def test_01_to_04_and_16_crud_validation_and_versioning(client: TestClient):
    org = _make_org_user(client)
    h = org["headers"]

    # 1. Create workflow
    graph_v1 = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Input", "config": {"required_fields": ["message"]}},
            {"id": "n_tr", "type": "transform", "label": "Map Fields", "config": {"mapping": {"summary": "input.message"}}},
            {"id": "n_end", "type": "end", "label": "Done", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "n_in", "target": "n_tr", "label": "default"},
            {"id": "e2", "source": "n_tr", "target": "n_end", "label": "default"},
        ],
    }
    cr = client.post(
        "/api/v1/workflows",
        headers=h,
        json={
            "name": "Lease Intake Pipeline",
            "description": "Validates and maps lease intake requests",
            "trigger_type": "manual",
            "graph_json": graph_v1,
        },
    )
    assert cr.status_code == 201, cr.text
    wf = cr.json()
    wf_id = wf["id"]
    assert wf["current_version"] == 1

    # 4. Validate valid & invalid graphs (including code-injection defense)
    val_ok = client.post(f"/api/v1/workflows/{wf_id}/validate", headers=h, json={"graph_json": graph_v1})
    assert val_ok.status_code == 200
    assert val_ok.json()["valid"] is True

    val_bad = client.post(
        f"/api/v1/workflows/{wf_id}/validate",
        headers=h,
        json={
            "graph_json": {
                "nodes": [{"id": "n_bad", "type": "transform", "config": {"cmd": "os.system('rm -rf /')"}}],
                "edges": [],
            }
        },
    )
    assert val_bad.status_code == 200
    assert val_bad.json()["valid"] is False
    assert any("prohibited code-execution" in e.lower() for e in val_bad.json()["errors"])

    # 2 & 16. Update workflow -> bumps version to v2
    graph_v2 = {
        "nodes": graph_v1["nodes"] + [
            {"id": "n_notif", "type": "notification_prep", "label": "Prep Alert", "config": {"channel": "email"}}
        ],
        "edges": [
            {"id": "e1", "source": "n_in", "target": "n_tr", "label": "default"},
            {"id": "e2", "source": "n_tr", "target": "n_notif", "label": "default"},
            {"id": "e3", "source": "n_notif", "target": "n_end", "label": "default"},
        ],
    }
    up = client.put(
        f"/api/v1/workflows/{wf_id}",
        headers=h,
        json={"description": "Updated v2 pipeline", "graph_json": graph_v2, "change_notes": "Added notification prep"},
    )
    assert up.status_code == 200, up.text
    assert up.json()["current_version"] == 2

    vers = client.get(f"/api/v1/workflows/{wf_id}/versions", headers=h)
    assert vers.status_code == 200
    assert len(vers.json()["versions"]) >= 2

    # Activate / Deactivate / Duplicate
    assert client.post(f"/api/v1/workflows/{wf_id}/deactivate", headers=h).json()["status"] == "paused"
    assert client.post(f"/api/v1/workflows/{wf_id}/activate", headers=h).json()["status"] == "active"
    dup = client.post(f"/api/v1/workflows/{wf_id}/duplicate", headers=h)
    assert dup.status_code == 201
    dup_id = dup.json()["id"]

    # 3. Delete workflow
    dl = client.delete(f"/api/v1/workflows/{dup_id}", headers=h)
    assert dl.status_code == 200 and dl.json()["deleted"] is True
    assert client.get(f"/api/v1/workflows/{dup_id}", headers=h).status_code == 404


# ---------------------------------------------------------------------------
# 5, 6, 7, 10, 15: Sequential, Conditional (AND/OR), Branching, Transform, Persistence
# ---------------------------------------------------------------------------
def test_05_06_07_10_15_sequential_conditional_branching_transform_and_persistence(client: TestClient):
    org = _make_org_user(client)
    h = org["headers"]

    graph = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Input", "config": {"required_fields": ["urgency", "amount"]}},
            {
                "id": "n_cond",
                "type": "condition",
                "label": "High Priority Check",
                "config": {
                    "logic": "AND",
                    "rules": [
                        {"field": "input.urgency", "op": "==", "value": "high"},
                        {"field": "input.amount", "op": ">=", "value": 1000},
                    ],
                },
            },
            {
                "id": "n_true_tr",
                "type": "transform",
                "label": "High Priority Transform",
                "config": {"mapping": {"tier": "input.urgency", "budget": "input.amount"}},
            },
            {
                "id": "n_false_notif",
                "type": "notification_prep",
                "label": "Standard Queue Notification",
                "config": {"channel": "email", "recipient": "ops@propertyops.io"},
            },
            {"id": "n_end", "type": "end", "label": "End", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "n_in", "target": "n_cond", "label": "default"},
            {"id": "e2", "source": "n_cond", "target": "n_true_tr", "label": "true"},
            {"id": "e3", "source": "n_cond", "target": "n_false_notif", "label": "false"},
            {"id": "e4", "source": "n_true_tr", "target": "n_end", "label": "default"},
            {"id": "e5", "source": "n_false_notif", "target": "n_end", "label": "default"},
        ],
    }
    wf_id = client.post(
        "/api/v1/workflows",
        headers=h,
        json={"name": "Conditional Routing WF", "trigger_type": "business_rule_matched", "graph_json": graph},
    ).json()["id"]

    # True branch
    ex_true = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {"urgency": "high", "amount": 2500}},
    )
    assert ex_true.status_code == 200, ex_true.text
    d_true = ex_true.json()
    assert d_true["status"] == "completed"
    visited_true = [s["node_key"] for s in d_true["steps"]]
    assert "n_true_tr" in visited_true and "n_false_notif" not in visited_true
    assert d_true["output_json"]["n_true_tr"]["transformed"]["budget"] == 2500

    # False branch
    ex_false = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {"urgency": "low", "amount": 200}},
    )
    assert ex_false.status_code == 200
    d_false = ex_false.json()
    visited_false = [s["node_key"] for s in d_false["steps"]]
    assert "n_false_notif" in visited_false and "n_true_tr" not in visited_false
    assert d_false["output_json"]["n_false_notif"]["pending_integration"] is True

    # 15. Execution persistence inspection
    insp = client.get(f"/api/v1/workflow-executions/{d_true['id']}", headers=h)
    assert insp.status_code == 200
    detail = insp.json()
    assert len(detail["steps"]) == 4
    assert len(detail["logs"]) >= 4


# ---------------------------------------------------------------------------
# 8 & 9: AI Agent Node & RAG Retrieval Node
# ---------------------------------------------------------------------------
def test_08_and_09_ai_agent_and_rag_retrieval_nodes(client: TestClient):
    org = _make_org_user(client)
    h = org["headers"]

    # Upload policy document for Phase 4 RAG
    up = client.post(
        "/api/v1/knowledge/documents",
        headers=h,
        data={"title": "Emergency Plumbing SLA", "category": "SOP"},
        files={"file": ("sla.txt", b"Emergency water leaks require vendor dispatch within 2 hours.", "text/plain")},
    )
    assert up.status_code in (200, 201), up.text

    graph = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Input", "config": {}},
            {"id": "n_rag", "type": "rag_retrieval", "label": "RAG Search", "config": {"top_k": 3}},
            {
                "id": "n_agent",
                "type": "ai_agent",
                "label": "Knowledge Agent",
                "config": {"agent_slug": "knowledge-retrieval-agent"},
            },
            {"id": "n_end", "type": "end", "label": "End", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "n_in", "target": "n_rag", "label": "default"},
            {"id": "e2", "source": "n_rag", "target": "n_agent", "label": "default"},
            {"id": "e3", "source": "n_agent", "target": "n_end", "label": "default"},
        ],
    }
    wf_id = client.post(
        "/api/v1/workflows",
        headers=h,
        json={"name": "RAG + Agent Workflow", "trigger_type": "manual", "graph_json": graph},
    ).json()["id"]

    ex = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {"query": "What is the SLA for emergency water leaks?", "message": "What is the SLA for emergency water leaks?"}},
    )
    assert ex.status_code == 200, ex.text
    d = ex.json()
    assert d["status"] == "completed"
    rag_step = next(s for s in d["steps"] if s["node_type"] == "rag_retrieval")
    agent_step = next(s for s in d["steps"] if s["node_type"] == "ai_agent")
    assert rag_step["output_json"]["matched_count"] >= 1
    assert agent_step["agent_execution_id"] is not None


# ---------------------------------------------------------------------------
# 11, 12, 13, 14, 17, 20: Schedule, Retry, Timeout, Cancel, Duplicate Event, Recovery
# ---------------------------------------------------------------------------
def test_11_12_13_14_17_20_schedule_cancel_duplicate_timeout_and_recovery(client: TestClient):
    org = _make_org_user(client)
    h = org["headers"]

    # Create workflow with required field so we can test failure + recovery
    graph_strict = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Input", "config": {"required_fields": ["ticket_id"]}},
            {"id": "n_delay", "type": "delay", "label": "Wait", "config": {"seconds": 1}},
            {"id": "n_end", "type": "end", "label": "End", "config": {}},
        ],
        "edges": [
            {"id": "e1", "source": "n_in", "target": "n_delay", "label": "default"},
            {"id": "e2", "source": "n_delay", "target": "n_end", "label": "default"},
        ],
    }
    wf_id = client.post(
        "/api/v1/workflows",
        headers=h,
        json={"name": "Reliability & Recovery WF", "trigger_type": "scheduled", "graph_json": graph_strict},
    ).json()["id"]

    # 11. Scheduled execution
    future_ts = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    sched = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {"ticket_id": 101}, "scheduled_for": future_ts},
    )
    assert sched.status_code == 200, sched.text
    sched_id = sched.json()["id"]
    assert sched.json()["status"] == "scheduled"

    # 14. Cancel scheduled execution
    canc = client.post(f"/api/v1/workflow-executions/{sched_id}/cancel", headers=h)
    assert canc.status_code == 200
    assert canc.json()["status"] == "cancelled"

    # 17. Duplicate event / idempotency prevention
    evt_key = f"evt-{uuid.uuid4().hex[:8]}"
    r1 = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {"ticket_id": 202}, "event_key": evt_key, "trigger_type": "ticket_created"},
    )
    r2 = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {"ticket_id": 202}, "event_key": evt_key, "trigger_type": "ticket_created"},
    )
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]

    # 12 & 20. Failure -> Update workflow -> Retry recovery
    fail_run = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=h,
        json={"input_data": {}, "max_retries": 2},
    )
    assert fail_run.status_code == 200
    fail_data = fail_run.json()
    assert fail_data["status"] == "failed"
    assert fail_data["steps"][0]["retry_attempt"] == 2

    # Fix workflow so ticket_id is no longer mandatory, then retry execution
    graph_fixed = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Input", "config": {}},
            {"id": "n_end", "type": "end", "label": "End", "config": {}},
        ],
        "edges": [{"id": "e1", "source": "n_in", "target": "n_end", "label": "default"}],
    }
    client.put(f"/api/v1/workflows/{wf_id}", headers=h, json={"graph_json": graph_fixed})
    recovered = client.post(f"/api/v1/workflow-executions/{fail_data['id']}/retry", headers=h)
    assert recovered.status_code == 200
    assert recovered.json()["status"] == "completed"
    assert recovered.json()["retry_count"] >= 1

    # 13. Timeout handling (test runner with 0s timeout directly via execute_workflow_sync)
    from app.database.session import SessionLocal
    from app.models import User, Workflow
    from app.services.workflow_engine.runner import execute_workflow_sync

    db = SessionLocal()
    try:
        wf_obj = db.query(Workflow).filter(Workflow.id == wf_id).first()
        u_obj = db.query(User).filter(User.id == org["user"]["id"]).first()
        timed_out = execute_workflow_sync(db, wf_obj, u_obj, input_data={}, timeout_seconds=0)
        assert timed_out.status == "failed"
        assert "timeout" in timed_out.error_message.lower()
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 18 & 19: Unauthorized Access & Cross-Organization Tenant Isolation
# ---------------------------------------------------------------------------
def test_18_and_19_security_rbac_and_tenant_isolation(client: TestClient):
    org_a = _make_org_user(client, role="org_admin")
    org_b = _make_org_user(client, role="org_admin")
    cust = _make_org_user(client, role="customer")

    # 18. Unauthenticated -> 401
    assert client.get("/api/v1/workflows").status_code == 401

    # 18. Customer role lacks workflows.manage -> 403
    cr_cust = client.post(
        "/api/v1/workflows",
        headers=cust["headers"],
        json={"name": "Unauthorized WF", "trigger_type": "manual"},
    )
    assert cr_cust.status_code == 403

    # 19. Cross-org isolation -> 404
    wf_a = client.post(
        "/api/v1/workflows",
        headers=org_a["headers"],
        json={"name": "Org A Confidential WF", "trigger_type": "manual"},
    ).json()
    ex_a = client.post(
        f"/api/v1/workflows/{wf_a['id']}/execute",
        headers=org_a["headers"],
        json={"input_data": {"message": "Private Org A run"}},
    ).json()

    assert client.get(f"/api/v1/workflows/{wf_a['id']}", headers=org_b["headers"]).status_code == 404
    assert client.post(f"/api/v1/workflows/{wf_a['id']}/execute", headers=org_b["headers"], json={}).status_code == 404
    assert client.get(f"/api/v1/workflow-executions/{ex_a['id']}", headers=org_b["headers"]).status_code == 404


# ---------------------------------------------------------------------------
# All 5 Real Business Workflows End-to-End Verification
# ---------------------------------------------------------------------------
def test_21_all_five_business_workflows_end_to_end(client: TestClient):
    org = _make_org_user(client)
    h = org["headers"]

    # Seed knowledge doc so RAG nodes retrieve grounded evidence
    client.post(
        "/api/v1/knowledge/documents",
        headers=h,
        data={"title": "PropertyOps Operations Handbook", "category": "Policies"},
        files={
            "file": (
                "handbook.txt",
                b"All urgent plumbing leaks are high priority. Commercial onboarding requires insurance certificate and HVAC inspection.",
                "text/plain",
            )
        },
    )

    tpl_res = client.get("/api/v1/workflows/templates", headers=h)
    assert tpl_res.status_code == 200
    templates = tpl_res.json()["templates"]
    assert len(templates) == 5

    sample_inputs = {
        "property-maintenance-management": {
            "customer_name": "Apex Logistics",
            "property_name": "Skyline Tower",
            "message": "Urgent water leak in Unit 402 basement valve",
            "urgency": "high",
        },
        "ai-customer-support": {
            "message": "What documents are required for commercial property onboarding?",
            "query": "commercial onboarding requirements",
        },
        "document-intelligence": {
            "document_title": "PropertyOps Operations Handbook",
            "query": "plumbing leaks high priority",
        },
        "property-management-onboarding": {
            "property_name": "Harbor View Plaza",
            "address": "500 Bay St",
            "city": "San Francisco",
            "units": 48,
            "query": "commercial onboarding insurance HVAC",
        },
        "business-reporting-automation": {
            "message": "Generate executive summary of portfolio occupancy and maintenance backlog",
        },
    }

    for tpl in templates:
        cr = client.post(
            "/api/v1/workflows",
            headers=h,
            json={
                "name": tpl["name"],
                "description": tpl["description"],
                "category": tpl["category"],
                "trigger_type": tpl["trigger_type"],
                "requires_approval": tpl.get("requires_approval", False),
                "graph_json": tpl["graph_json"],
            },
        )
        assert cr.status_code == 201, f"Failed creating {tpl['slug']}: {cr.text}"
        wf_id = cr.json()["id"]

        ex = client.post(
            f"/api/v1/workflows/{wf_id}/execute",
            headers=h,
            json={"input_data": sample_inputs[tpl["slug"]], "trigger_type": tpl["trigger_type"]},
        )
        assert ex.status_code == 200, f"Failed executing {tpl['slug']}: {ex.text}"
        data = ex.json()
        expected_statuses = ("completed", "awaiting_approval")
        assert data["status"] in expected_statuses, f"{tpl['slug']} -> {data['status']}: {data['error_message']}"
        assert len(data["steps"]) >= 3

    # Verify stats endpoint reflects all created & executed workflows
    stats = client.get("/api/v1/workflows/stats", headers=h)
    assert stats.status_code == 200
    assert stats.json()["total_workflows"] >= 5
    assert stats.json()["total_executions"] >= 5
