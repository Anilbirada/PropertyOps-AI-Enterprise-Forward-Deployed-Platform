"""
Phase 7 Comprehensive Human-in-the-Loop Governance & Enterprise Integrations Test Suite.
Covers all 20 required security, approval, integration, webhook, and end-to-end workflow scenarios.
"""
import json
import os
import sys
import uuid
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.database.session import SessionLocal
from app.main import app
from app.models import IntegrationCredential
from app.services.integrations.webhooks import compute_webhook_signature


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register(client: TestClient, role: str = "org_admin", org_name: str | None = None):
    uid = uuid.uuid4().hex[:8]
    r = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"P7 {role} {uid}",
            "email": f"p7_{role}_{uid}@propertyops-p7.io",
            "password": "Governance#2026",
            "role": role,
            "organization_name": org_name or f"P7Org-{uid}",
        },
    )
    assert r.status_code == 201, r.text
    d = r.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


def _add_same_org_user(client: TestClient, admin_headers: dict, role: str = "property_manager"):
    uid = uuid.uuid4().hex[:8]
    email = f"p7_member_{role}_{uid}@propertyops-p7.io"
    r = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "full_name": f"Member {role} {uid}",
            "email": email,
            "password": "Governance#2026",
            "role": role,
            "department": "Operations",
        },
    )
    assert r.status_code == 201, r.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Governance#2026"})
    assert login.status_code == 200, login.text
    d = login.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


# ---------------------------------------------------------------------------
# 1, 2, 3, 4, 5, 6, 7, 8: Approval Lifecycle, Separation of Duties, Expiry & RBAC
# ---------------------------------------------------------------------------
def test_01_to_08_approval_lifecycle_rbac_self_approval_and_expiry(client: TestClient):
    admin = _register(client, role="org_admin")
    admin_2 = _add_same_org_user(client, admin["headers"], role="org_admin")
    support = _add_same_org_user(client, admin["headers"], role="support_agent")
    customer = _add_same_org_user(client, admin["headers"], role="customer")

    # Verify all 10 policies seeded
    pol_res = client.get("/api/v1/approvals/policies", headers=admin["headers"])
    assert pol_res.status_code == 200
    assert len(pol_res.json()["policies"]) == 10

    # 1 & 2. Admin 2 creates approval request (with assignment to Admin 1)
    cr = client.post(
        "/api/v1/approvals",
        headers=admin_2["headers"],
        json={
            "title": "Approve Emergency HVAC Vendor Dispatch",
            "category": "maintenance_work_orders",
            "risk_level": "high",
            "amount": 3200.0,
            "description": "Chiller compressor replacement at Skyline Tower",
            "ai_explanation": "Maintenance Triage Agent classified urgency=high.",
            "assigned_approver_id": admin["user"]["id"],
            "proposed_action": {
                "integration_slug": "erp",
                "operation": "create_work_order",
                "payload": {"property": "Skyline Tower", "vendor": "Arctic HVAC"},
            },
        },
    )
    assert cr.status_code == 201, cr.text
    appr_id = cr.json()["id"]

    det = client.get(f"/api/v1/approvals/{appr_id}", headers=admin["headers"])
    assert det.status_code == 200
    assert len(det.json()["assignments"]) >= 1

    # 8. Separation of duties: Admin 2 has approvals.manage, yet CANNOT self-approve their own request
    self_appr = client.post(f"/api/v1/approvals/{appr_id}/approve", headers=admin_2["headers"], json={"notes": "Self"})
    assert self_appr.status_code == 403
    assert "self-approve" in self_appr.text.lower()

    # 7. Unauthorized roles (customer / support_agent) cannot approve high-risk work order
    assert client.post(f"/api/v1/approvals/{appr_id}/approve", headers=customer["headers"], json={}).status_code == 403
    assert client.post(f"/api/v1/approvals/{appr_id}/approve", headers=support["headers"], json={}).status_code == 403

    # Request more info -> info_requested
    info = client.post(
        f"/api/v1/approvals/{appr_id}/request-information",
        headers=admin["headers"],
        json={"question": "Please confirm warranty coverage before dispatch."},
    )
    assert info.status_code == 200
    assert info.json()["status"] == "info_requested"

    # 3. Authorized Org Admin approves -> executes ERP sandbox integration
    ok = client.post(
        f"/api/v1/approvals/{appr_id}/approve",
        headers=admin["headers"],
        json={"notes": "Warranty confirmed; approved for dispatch."},
    )
    assert ok.status_code == 200, ok.text
    ok_data = ok.json()
    assert ok_data["status"] == "approved"
    assert ok_data["execution_verified"] is True
    assert ok_data["external_operation_id"].startswith("SBX-ERP-")

    # 5. Duplicate approval prevention -> 400
    dup = client.post(f"/api/v1/approvals/{appr_id}/approve", headers=admin["headers"], json={"notes": "Again"})
    assert dup.status_code == 400

    # 4. Rejection flow
    cr2 = client.post(
        "/api/v1/approvals",
        headers=admin_2["headers"],
        json={"title": "Unbudgeted Lobby Remodel", "category": "financial_actions", "amount": 45000.0},
    ).json()
    rej = client.post(
        f"/api/v1/approvals/{cr2['id']}/reject",
        headers=admin["headers"],
        json={"notes": "Deferred to Q3 capital budget."},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    # 6. Expiration enforcement
    cr_exp = client.post(
        "/api/v1/approvals",
        headers=admin_2["headers"],
        json={"title": "Expired Quote Approval", "category": "vendor_assignment", "expiry_hours": -2},
    ).json()
    exp_try = client.post(f"/api/v1/approvals/{cr_exp['id']}/approve", headers=admin["headers"], json={})
    assert exp_try.status_code == 409
    assert "expired" in exp_try.text.lower()

    # Verify history & stats endpoints
    hist = client.get(f"/api/v1/approvals/{appr_id}/history", headers=admin["headers"])
    assert hist.status_code == 200 and len(hist.json()["history"]) >= 3
    stats = client.get("/api/v1/approvals/stats", headers=admin["headers"])
    assert stats.status_code == 200
    assert stats.json()["approved"] >= 1 and stats.json()["rejected"] >= 1 and stats.json()["expired"] >= 1


# ---------------------------------------------------------------------------
# 11, 12, 13, 14, 15, 19: Integrations, Credentials Security, Retries, Idempotency
# ---------------------------------------------------------------------------
def test_11_to_15_and_19_integrations_credentials_retries_and_idempotency(client: TestClient):
    admin = _register(client, role="org_admin")
    h = admin["headers"]

    # List seeds all 7 enterprise connectors in sandbox mode
    lst = client.get("/api/v1/integrations", headers=h)
    assert lst.status_code == 200
    integs = lst.json()
    assert len(integs) >= 7
    erp = next(i for i in integs if i["slug"] == "erp")
    assert erp["mode"] == "sandbox" and erp["simulated"] is True

    # 19. Save secret credential -> encrypted in DB, masked in API
    secret_val = "sk_live_enterprise_secret_987654321"
    upd = client.put(
        f"/api/v1/integrations/{erp['id']}",
        headers=h,
        json={"credentials": {"api_key": secret_val}},
    )
    assert upd.status_code == 200
    assert secret_val not in upd.text
    assert upd.json()["credentials_configured"][0]["masked_preview"] == "****4321"

    db = SessionLocal()
    try:
        cred_row = (
            db.query(IntegrationCredential)
            .filter(IntegrationCredential.integration_id == erp["id"], IntegrationCredential.key_name == "api_key")
            .first()
        )
        assert cred_row is not None
        assert cred_row.encrypted_value.startswith("v1:")
        assert secret_val not in cred_row.encrypted_value
    finally:
        db.close()

    # 11. Sandbox connection test succeeds
    tst = client.post(f"/api/v1/integrations/{erp['id']}/test", headers=h)
    assert tst.status_code == 200
    assert tst.json()["ok"] is True and tst.json()["simulated"] is True

    # 14. Transient failures recovered via retry
    idemp_retry = f"retry-op-{uuid.uuid4().hex[:8]}"
    ret = client.post(
        f"/api/v1/integrations/{erp['id']}/execute",
        headers=h,
        json={
            "operation": "create_work_order",
            "payload": {"unit": "402", "simulate_transient_failures": 2},
            "idempotency_key": idemp_retry,
            "max_retries": 2,
        },
    )
    assert ret.status_code == 200, ret.text
    assert ret.json()["retry_count"] == 2
    ext_ref = ret.json()["external_ref_id"]

    # 15. Duplicate external operation prevention
    dup_op = client.post(
        f"/api/v1/integrations/{erp['id']}/execute",
        headers=h,
        json={
            "operation": "create_work_order",
            "payload": {"unit": "402"},
            "idempotency_key": idemp_retry,
        },
    )
    assert dup_op.status_code == 200
    assert dup_op.json()["duplicate_prevented"] is True
    assert dup_op.json()["external_ref_id"] == ext_ref

    # 13. Permanent external API failure -> 502 & logged
    fail_op = client.post(
        f"/api/v1/integrations/{erp['id']}/execute",
        headers=h,
        json={
            "operation": "create_work_order",
            "payload": {"simulate_permanent_failure": True},
            "idempotency_key": f"fail-{uuid.uuid4().hex[:8]}",
            "max_retries": 1,
        },
    )
    assert fail_op.status_code == 502

    # Verify executions list & single execution inspection
    ex_list = client.get(f"/api/v1/integrations/{erp['id']}/executions", headers=h)
    assert ex_list.status_code == 200 and len(ex_list.json()["executions"]) >= 2
    ex_id = ex_list.json()["executions"][0]["id"]
    assert client.get(f"/api/v1/integration-executions/{ex_id}", headers=h).status_code == 200

    # 12. Invalid credentials rejected cleanly
    client.put(f"/api/v1/integrations/{erp['id']}", headers=h, json={"credentials": {"api_key": "invalid_bad_key"}})
    bad_tst = client.post(f"/api/v1/integrations/{erp['id']}/test", headers=h)
    assert bad_tst.status_code == 200
    assert bad_tst.json()["ok"] is False
    assert bad_tst.json()["status"] == "degraded"

    # Activate / Deactivate
    assert client.post(f"/api/v1/integrations/{erp['id']}/deactivate", headers=h).json()["is_active"] is False
    assert client.post(f"/api/v1/integrations/{erp['id']}/activate", headers=h).json()["is_active"] is True


# ---------------------------------------------------------------------------
# 16 & 17: Webhook Signature Validation & Replay Protection
# ---------------------------------------------------------------------------
def test_16_and_17_webhook_signature_and_replay_protection(client: TestClient):
    payload = {"event_id": f"wa_evt_{uuid.uuid4().hex[:8]}", "event_type": "message_delivered", "status": "delivered"}
    raw = json.dumps(payload).encode("utf-8")

    # 16. Invalid signature -> 401
    bad = client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": "sha256=deadbeef"},
    )
    assert bad.status_code == 401

    # 16. Valid HMAC-SHA256 signature -> 200
    valid_sig = compute_webhook_signature("whatsapp", raw)
    good = client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": valid_sig},
    )
    assert good.status_code == 200, good.text
    assert good.json()["signature_valid"] is True

    # 17. Replay same event_id -> 409 Conflict
    replay = client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": valid_sig},
    )
    assert replay.status_code == 409


# ---------------------------------------------------------------------------
# 18: Cross-Organization Tenant Isolation
# ---------------------------------------------------------------------------
def test_18_cross_organization_isolation(client: TestClient):
    org_a = _register(client, role="org_admin")
    org_b = _register(client, role="org_admin")

    appr_a = client.post(
        "/api/v1/approvals",
        headers=org_a["headers"],
        json={"title": "Org A Secret Approval", "category": "financial_actions", "amount": 9000},
    ).json()
    integs_a = client.get("/api/v1/integrations", headers=org_a["headers"]).json()
    integ_a_id = integs_a[0]["id"]

    assert client.get(f"/api/v1/approvals/{appr_a['id']}", headers=org_b["headers"]).status_code == 404
    assert client.post(f"/api/v1/approvals/{appr_a['id']}/approve", headers=org_b["headers"], json={}).status_code == 404
    assert client.get(f"/api/v1/integrations/{integ_a_id}", headers=org_b["headers"]).status_code == 404
    assert client.post(f"/api/v1/integrations/{integ_a_id}/test", headers=org_b["headers"]).status_code == 404


# ---------------------------------------------------------------------------
# 9, 10, 20: End-to-End Maintenance Approval Workflow (Pause -> Approve -> Integration -> Resume)
# ---------------------------------------------------------------------------
def test_09_10_20_end_to_end_maintenance_approval_workflow(client: TestClient):
    admin = _register(client, role="org_admin")
    requester_admin = _add_same_org_user(client, admin["headers"], role="org_admin")

    # Build real maintenance workflow with Phase 5 Triage Agent + Approval Gate wired to ERP work order
    graph = {
        "nodes": [
            {"id": "n_in", "type": "input", "label": "Maintenance Complaint", "config": {"required_fields": ["message"]}},
            {
                "id": "n_triage",
                "type": "ai_agent",
                "label": "Maintenance Triage Agent",
                "config": {"agent_slug": "maintenance-triage-agent", "prompt_template": "{{input.message}}"},
            },
            {
                "id": "n_appr",
                "type": "approval_required",
                "label": "Vendor Dispatch Approval",
                "config": {
                    "title": "Approve Water Leak Vendor Work Order",
                    "reason": "High-urgency water leakage requires manager authorization before ERP dispatch.",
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
            {"id": "e2", "source": "n_triage", "target": "n_appr", "label": "default"},
            {"id": "e3", "source": "n_appr", "target": "n_end", "label": "default"},
        ],
    }

    wf_id = client.post(
        "/api/v1/workflows",
        headers=admin["headers"],
        json={
            "name": "E2E Water Leak Governance Workflow",
            "trigger_type": "ticket_created",
            "requires_approval": True,
            "graph_json": graph,
        },
    ).json()["id"]

    # 9. Requester triggers workflow -> pauses at approval_required & auto-creates ApprovalRequest
    ex = client.post(
        f"/api/v1/workflows/{wf_id}/execute",
        headers=requester_admin["headers"],
        json={
            "input_data": {
                "message": "Major water leakage in Unit 305 riser pipe, estimated cost $4200",
                "estimated_cost": 4200,
                "property": "Skyline Tower",
            }
        },
    )
    assert ex.status_code == 200, ex.text
    ex_data = ex.json()
    assert ex_data["status"] == "awaiting_approval"
    assert ex_data["approval_id"] is not None
    approval_id = ex_data["approval_id"]
    exec_id = ex_data["id"]

    # 10 & 20. Org Admin approves -> ERP sandbox executes work order -> Workflow resumes to completed!
    approved = client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers=admin["headers"],
        json={"notes": "Approved emergency plumbing vendor work order."},
    )
    assert approved.status_code == 200, approved.text
    ap_data = approved.json()
    assert ap_data["status"] == "approved"
    assert ap_data["execution_verified"] is True
    assert ap_data["external_operation_id"].startswith("SBX-ERP-")
    assert ap_data["workflow_resumed"] is True
    assert ap_data["workflow_execution_id"] == exec_id

    # Verify workflow execution is now completed with approval_resume step & logs
    wf_detail = client.get(f"/api/v1/workflow-executions/{exec_id}", headers=admin["headers"])
    assert wf_detail.status_code == 200
    wd = wf_detail.json()
    assert wd["status"] == "completed"
    assert any(s["node_key"] == "approval_resume" for s in wd["steps"])
    assert wd["output_json"]["approval_decision"]["external_operation_id"] == ap_data["external_operation_id"]
