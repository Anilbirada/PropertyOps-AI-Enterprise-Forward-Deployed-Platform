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


def _register_user(client: TestClient, role: str = "admin", org_name: str | None = None):
    uid = uuid.uuid4().hex[:8]
    email = f"user_{uid}@enterprise-test.io"
    password = "SecurePassword@123"
    payload = {
        "full_name": f"Test User {uid}",
        "email": email,
        "password": password,
        "role": role,
        "department": "Engineering",
    }
    if org_name:
        payload["organization_name"] = org_name
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {
        "email": email,
        "password": password,
        "access_token": data["access_token"],
        "refresh_token": data["refresh_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "user": data["user"],
    }


def test_health_and_security_headers(client: TestClient):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert r.headers.get("X-Request-ID")


def test_unauthorized_access_rejected(client: TestClient):
    assert client.get("/api/v1/dashboard/overview").status_code == 401
    assert client.get("/api/v1/customers", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401
    assert client.get("/api/v1/tickets").status_code == 401


def test_authentication_lifecycle_refresh_logout_and_reset(client: TestClient):
    acct = _register_user(client, role="admin", org_name=f"AuthOrg-{uuid.uuid4().hex[:6]}")

    # /me works
    me = client.get("/api/v1/auth/me", headers=acct["headers"])
    assert me.status_code == 200
    assert me.json()["email"] == acct["email"]

    # Refresh token rotates and revokes old refresh token
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": acct["refresh_token"]})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]
    new_refresh = ref.json()["refresh_token"]
    assert new_access != acct["access_token"]

    # Reusing old refresh token must fail (401)
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": acct["refresh_token"]})
    assert reused.status_code == 401

    # Logout revokes current access + refresh tokens
    out = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_access}"},
        json={"refresh_token": new_refresh},
    )
    assert out.status_code == 200

    # Revoked access token is rejected immediately
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 401

    # Forgot password & Reset password flow
    fp = client.post("/api/v1/auth/forgot-password", json={"email": acct["email"]})
    assert fp.status_code == 200
    reset_code = fp.json()["dev_reset_token"]
    assert reset_code

    rp = client.post(
        "/api/v1/auth/reset-password",
        json={"email": acct["email"], "reset_token": reset_code, "new_password": "NewEnterprise@456"},
    )
    assert rp.status_code == 200

    # Old password fails, new password succeeds
    assert client.post("/api/v1/auth/login", json={"email": acct["email"], "password": acct["password"]}).status_code == 401
    ok_login = client.post("/api/v1/auth/login", json={"email": acct["email"], "password": "NewEnterprise@456"})
    assert ok_login.status_code == 200


def test_rbac_authorization_enforcement(client: TestClient):
    support = _register_user(client, role="support_agent", org_name=f"RbacOrg-{uuid.uuid4().hex[:6]}")

    # Support agent can read dashboard and customers
    assert client.get("/api/v1/dashboard/overview", headers=support["headers"]).status_code == 200
    assert client.get("/api/v1/customers", headers=support["headers"]).status_code == 200

    # Support agent is forbidden (403) from creating customers or accessing admin management
    assert (
        client.post(
            "/api/v1/customers",
            headers=support["headers"],
            json={"name": "Blocked", "company": "Blocked Corp", "email": "blocked@example.com"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/admin/users", headers=support["headers"]).status_code == 403


def test_multi_tenant_organization_isolation(client: TestClient):
    org_a = _register_user(client, role="admin", org_name=f"TenantA-{uuid.uuid4().hex[:6]}")
    org_b = _register_user(client, role="admin", org_name=f"TenantB-{uuid.uuid4().hex[:6]}")
    assert org_a["user"]["organization_id"] != org_b["user"]["organization_id"]

    # Org A creates a customer, property, ticket, and knowledge document
    cust = client.post(
        "/api/v1/customers",
        headers=org_a["headers"],
        json={"name": "Alice OrgA", "company": "OrgA Holdings", "email": "alice@orga.example"},
    )
    assert cust.status_code == 201
    cust_id = cust.json()["id"]

    prop = client.post(
        "/api/v1/properties",
        headers=org_a["headers"],
        json={
            "name": "OrgA Tower",
            "code": f"ORGA-{uuid.uuid4().hex[:4].upper()}",
            "address": "100 Main St",
            "city": "New York",
            "monthly_revenue": 120000,
        },
    )
    assert prop.status_code == 201
    prop_id = prop.json()["id"]

    doc = client.post(
        "/api/v1/knowledge/documents",
        headers=org_a["headers"],
        data={"title": "OrgA Confidential SOP", "category": "Compliance"},
        files={"file": ("orga_secret.txt", b"Secret OrgA vault protocol zebra-quantum-991.", "text/plain")},
    )
    assert doc.status_code == 201
    doc_id = doc.json()["id"]

    # Org B MUST NOT be able to view, update, delete, or RAG-search Org A's records
    assert client.get(f"/api/v1/customers/{cust_id}", headers=org_b["headers"]).status_code == 404
    assert client.put(f"/api/v1/customers/{cust_id}", headers=org_b["headers"], json={"name": "Hijack"}).status_code == 404
    assert client.delete(f"/api/v1/customers/{cust_id}", headers=org_b["headers"]).status_code == 404
    assert client.get(f"/api/v1/properties/{prop_id}", headers=org_b["headers"]).status_code == 404
    assert client.delete(f"/api/v1/knowledge/documents/{doc_id}", headers=org_b["headers"]).status_code == 404

    # Org B RAG search must return 0 matches for Org A's secret keyword
    rag_b = client.get("/api/v1/knowledge/search?query=zebra-quantum-991", headers=org_b["headers"])
    assert rag_b.status_code == 200
    assert rag_b.json()["count"] == 0


def test_crud_constraints_validation_and_workflows(client: TestClient):
    admin = _register_user(client, role="admin", org_name=f"CrudOrg-{uuid.uuid4().hex[:6]}")
    h = admin["headers"]

    # Validation error (422) on invalid email & negative portfolio_value
    bad = client.post(
        "/api/v1/customers",
        headers=h,
        json={"name": "A", "company": "B", "email": "not-an-email", "portfolio_value": -50},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"

    # Create customer + duplicate email constraint (409)
    c1 = client.post(
        "/api/v1/customers",
        headers=h,
        json={"name": "Jane Exec", "company": "Summit REIT", "email": "jane@summit.example", "portfolio_value": 5000000},
    )
    assert c1.status_code == 201
    dup = client.post(
        "/api/v1/customers",
        headers=h,
        json={"name": "Jane Dup", "company": "Summit REIT", "email": "jane@summit.example"},
    )
    assert dup.status_code == 409

    # Create property + duplicate code constraint (409) + occupancy validation (422)
    code = f"PROP-{uuid.uuid4().hex[:4].upper()}"
    p1 = client.post(
        "/api/v1/properties",
        headers=h,
        json={"name": "Summit Plaza", "code": code, "address": "500 Park Ave", "city": "Boston", "occupancy_rate": 95},
    )
    assert p1.status_code == 201
    assert client.post(
        "/api/v1/properties",
        headers=h,
        json={"name": "Dup", "code": code, "address": "500 Park Ave", "city": "Boston"},
    ).status_code == 409
    assert client.post(
        "/api/v1/properties",
        headers=h,
        json={"name": "BadOcc", "code": "BAD-OCC", "address": "1 St", "city": "NY", "occupancy_rate": 150},
    ).status_code == 422

    # Ticket > $2,500 auto-creates pending Approval Request -> approve it via /approve
    t1 = client.post(
        "/api/v1/tickets",
        headers=h,
        json={
            "property_id": p1.json()["id"],
            "title": "Main Chiller Compressor Replacement",
            "category": "HVAC",
            "priority": "critical",
            "estimated_cost": 6500,
        },
    )
    assert t1.status_code == 201
    assert t1.json()["status"] == "pending_approval"

    approvals = client.get("/api/v1/approvals?status=pending", headers=h)
    assert approvals.status_code == 200
    assert len(approvals.json()["items"]) >= 1
    appr_id = approvals.json()["items"][0]["id"]

    approved = client.post(f"/api/v1/approvals/{appr_id}/approve", headers=h, json={"notes": "Approved in pytest"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    # Re-rejecting an already approved item fails (400)
    assert client.post(f"/api/v1/approvals/{appr_id}/reject", headers=h, json={"notes": "Too late"}).status_code == 400

    # AI Agents list + executions + execute + dashboard activities + analytics CSV export
    agents = client.get("/api/v1/agents", headers=h)
    assert agents.status_code == 200
    assert len(agents.json()["agents"]) == 5
    aid = agents.json()["agents"][0]["id"]

    ex = client.post(f"/api/v1/agents/{aid}/execute", headers=h, json={"task_input": "Check critical SLA status"})
    assert ex.status_code == 200
    ex_list = client.get(f"/api/v1/agents/{aid}/executions", headers=h)
    assert ex_list.status_code == 200
    assert len(ex_list.json()["items"]) >= 1

    assert client.get("/api/v1/dashboard/activities", headers=h).status_code == 200
    assert client.get("/api/v1/notifications", headers=h).status_code == 200
    assert client.get("/api/v1/analytics/overview", headers=h).status_code == 200
    assert client.get("/api/v1/analytics/export?report_type=customers", headers=h).status_code == 200
