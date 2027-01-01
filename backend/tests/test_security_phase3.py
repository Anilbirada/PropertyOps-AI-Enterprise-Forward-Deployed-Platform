"""
Phase 3 Automated Security Test Suite — 18 Enterprise Security & RBAC Scenarios.
"""
import os
import sys
import uuid
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.core.security import create_access_token
from app.database.session import SessionLocal
from app.main import app
from app.middleware.security import RateLimitMiddleware
from app.models import User


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register(client: TestClient, role: str, org_name: str | None = None):
    uid = uuid.uuid4().hex[:8]
    email = f"sec_{role}_{uid}@propertyops-sec.io"
    password = "StrongEnterprise#2026"
    body = {
        "full_name": f"{role.title()} {uid}",
        "email": email,
        "password": password,
        "role": role,
        "department": "SecurityQA",
    }
    if org_name:
        body["organization_name"] = org_name
    r = client.post("/api/v1/auth/register", json=body)
    assert r.status_code == 201, r.text
    d = r.json()
    return {
        "email": email,
        "password": password,
        "access_token": d["access_token"],
        "refresh_token": d["refresh_token"],
        "session_id": d["session_id"],
        "headers": {"Authorization": f"Bearer {d['access_token']}"},
        "user": d["user"],
    }


def test_01_valid_user_login_and_argon2id_hash(client: TestClient):
    acct = _register(client, "org_admin", org_name=f"SecOrg1-{uuid.uuid4().hex[:5]}")
    res = client.post("/api/v1/auth/login", json={"email": acct["email"], "password": acct["password"]})
    assert res.status_code == 200
    body = res.json()
    assert body["access_token"] and body["refresh_token"]
    assert "users.view" in body["user"]["permissions"]

    # Confirm Argon2id hash (never plain-text)
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.email == acct["email"]).first()
        assert u is not None
        assert u.hashed_password.startswith("$argon2id$")
        assert acct["password"] not in u.hashed_password
    finally:
        db.close()

    # Login history recorded
    hist = client.get("/api/v1/auth/login-history", headers=acct["headers"])
    assert hist.status_code == 200
    assert any(h["success"] is True for h in hist.json())


def test_02_invalid_password_rejected_and_tracked(client: TestClient):
    acct = _register(client, "property_manager", org_name=f"SecOrg2-{uuid.uuid4().hex[:5]}")
    bad = client.post("/api/v1/auth/login", json={"email": acct["email"], "password": "WrongPassword!999"})
    assert bad.status_code == 401
    hist = client.get("/api/v1/auth/login-history", headers=acct["headers"])
    assert any(h["success"] is False and "invalid_password" in h["failure_reason"] for h in hist.json())


def test_03_invalid_email_rejected(client: TestClient):
    r1 = client.post("/api/v1/auth/login", json={"email": "not-an-email", "password": "Password@123"})
    assert r1.status_code == 422
    r2 = client.post("/api/v1/auth/login", json={"email": "nonexistent@example.com", "password": "Password@123"})
    assert r2.status_code == 401


def test_04_duplicate_registration_rejected(client: TestClient):
    acct = _register(client, "customer", org_name=f"SecOrg4-{uuid.uuid4().hex[:5]}")
    dup = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Dup User", "email": acct["email"], "password": "Password@123", "role": "customer"},
    )
    assert dup.status_code == 409


def test_05_password_reset_flow(client: TestClient):
    acct = _register(client, "customer", org_name=f"SecOrg5-{uuid.uuid4().hex[:5]}")
    fp = client.post("/api/v1/auth/forgot-password", json={"email": acct["email"]})
    assert fp.status_code == 200
    code = fp.json()["dev_reset_token"]
    assert code

    rp = client.post(
        "/api/v1/auth/reset-password",
        json={"email": acct["email"], "reset_token": code, "new_password": "ResetPassword#987"},
    )
    assert rp.status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": acct["email"], "password": acct["password"]}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": acct["email"], "password": "ResetPassword#987"}).status_code == 200


def test_06_expired_access_token_rejected(client: TestClient):
    acct = _register(client, "org_admin", org_name=f"SecOrg6-{uuid.uuid4().hex[:5]}")
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.email == acct["email"]).first()
        expired_token = create_access_token(u, session_id=acct["session_id"], expires_seconds=-30)
    finally:
        db.close()

    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert res.status_code == 401


def test_07_refresh_token_rotation(client: TestClient):
    acct = _register(client, "org_admin", org_name=f"SecOrg7-{uuid.uuid4().hex[:5]}")
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": acct["refresh_token"]})
    assert ref.status_code == 200
    assert ref.json()["refresh_token"] != acct["refresh_token"]
    # Old refresh token cannot be reused
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": acct["refresh_token"]}).status_code == 401


def test_08_revoked_token_rejected_after_logout(client: TestClient):
    acct = _register(client, "org_admin", org_name=f"SecOrg8-{uuid.uuid4().hex[:5]}")
    out = client.post("/api/v1/auth/logout", headers=acct["headers"], json={"refresh_token": acct["refresh_token"]})
    assert out.status_code == 200
    assert client.get("/api/v1/auth/me", headers=acct["headers"]).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": acct["refresh_token"]}).status_code == 401


def test_09_unauthorized_api_access(client: TestClient):
    assert client.get("/api/v1/dashboard/overview").status_code == 401
    assert client.get("/api/v1/admin/users", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_10_org_admin_permissions(client: TestClient):
    admin = _register(client, "org_admin", org_name=f"SecOrg10-{uuid.uuid4().hex[:5]}")
    assert client.get("/api/v1/admin/users", headers=admin["headers"]).status_code == 200
    assert client.get("/api/v1/admin/organization", headers=admin["headers"]).status_code == 200
    # Org Admin cannot access Platform Super Admin multi-org listing
    assert client.get("/api/v1/admin/organizations", headers=admin["headers"]).status_code == 403


def test_11_property_manager_permissions(client: TestClient):
    pm = _register(client, "property_manager", org_name=f"SecOrg11-{uuid.uuid4().hex[:5]}")
    # Allowed: create property, manage customers, view tickets
    p = client.post(
        "/api/v1/properties",
        headers=pm["headers"],
        json={"name": "PM Asset", "code": f"PM-{uuid.uuid4().hex[:4].upper()}", "address": "10 Oak", "city": "Denver"},
    )
    assert p.status_code == 201
    # Forbidden: delete property (properties.delete), manage users (users.view)
    assert client.delete(f"/api/v1/properties/{p.json()['id']}", headers=pm["headers"]).status_code == 403
    assert client.get("/api/v1/admin/users", headers=pm["headers"]).status_code == 403


def test_12_support_agent_permissions(client: TestClient):
    sa = _register(client, "support_agent", org_name=f"SecOrg12-{uuid.uuid4().hex[:5]}")
    # Allowed: view customers, create/manage tickets, use AI assistant
    assert client.get("/api/v1/customers", headers=sa["headers"]).status_code == 200
    assert client.get("/api/v1/assistant/conversations", headers=sa["headers"]).status_code == 200
    # Forbidden: create customers, create properties, approve requests
    assert client.post(
        "/api/v1/customers",
        headers=sa["headers"],
        json={"name": "No", "company": "No Corp", "email": "no@example.com"},
    ).status_code == 403
    assert client.get("/api/v1/approvals", headers=sa["headers"]).status_code == 403


def test_13_customer_access_restrictions(client: TestClient):
    cust = _register(client, "customer", org_name=f"SecOrg13-{uuid.uuid4().hex[:5]}")
    # Allowed: dashboard, properties view, create own ticket
    assert client.get("/api/v1/properties", headers=cust["headers"]).status_code == 200
    t = client.post("/api/v1/tickets", headers=cust["headers"], json={"title": "Leaky faucet in unit 4B", "priority": "low"})
    assert t.status_code == 201
    # Forbidden: customers list, AI agents, approvals, admin settings, ticket management
    assert client.get("/api/v1/customers", headers=cust["headers"]).status_code == 403
    assert client.get("/api/v1/agents", headers=cust["headers"]).status_code == 403
    assert client.get("/api/v1/admin/users", headers=cust["headers"]).status_code == 403
    assert client.put(f"/api/v1/tickets/{t.json()['id']}", headers=cust["headers"], json={"status": "closed"}).status_code == 403


def test_14_cross_organization_data_isolation(client: TestClient):
    org_a = _register(client, "org_admin", org_name=f"IsoA-{uuid.uuid4().hex[:5]}")
    org_b = _register(client, "org_admin", org_name=f"IsoB-{uuid.uuid4().hex[:5]}")

    c = client.post(
        "/api/v1/customers",
        headers=org_a["headers"],
        json={"name": "OrgA Client", "company": "OrgA Corp", "email": "client@orga.io"},
    )
    assert c.status_code == 201
    cid = c.json()["id"]

    # Org B cannot view, modify, or delete Org A's customer
    assert client.get(f"/api/v1/customers/{cid}", headers=org_b["headers"]).status_code == 404
    assert client.put(f"/api/v1/customers/{cid}", headers=org_b["headers"], json={"name": "Tamper"}).status_code == 404
    assert client.delete(f"/api/v1/customers/{cid}", headers=org_b["headers"]).status_code == 404


def test_15_idor_protection_same_org_customers(client: TestClient):
    # Create an org admin and two customers in the SAME organization
    admin = _register(client, "org_admin", org_name=f"IdorOrg-{uuid.uuid4().hex[:5]}")
    u1_email = f"c1_{uuid.uuid4().hex[:6]}@idor.io"
    u2_email = f"c2_{uuid.uuid4().hex[:6]}@idor.io"
    for em in (u1_email, u2_email):
        r = client.post(
            "/api/v1/admin/users",
            headers=admin["headers"],
            json={"full_name": "Tenant", "email": em, "password": "TenantPassword#1", "role": "customer"},
        )
        assert r.status_code == 201

    c1_tok = client.post("/api/v1/auth/login", json={"email": u1_email, "password": "TenantPassword#1"}).json()["access_token"]
    c2_tok = client.post("/api/v1/auth/login", json={"email": u2_email, "password": "TenantPassword#1"}).json()["access_token"]

    # Customer 1 creates a ticket
    t1 = client.post(
        "/api/v1/tickets",
        headers={"Authorization": f"Bearer {c1_tok}"},
        json={"title": "Customer 1 Private Ticket", "priority": "medium"},
    )
    assert t1.status_code == 201
    tid = t1.json()["id"]

    # Customer 2 in the SAME org cannot read or message Customer 1's ticket (403 IDOR block)
    assert client.get(f"/api/v1/tickets/{tid}", headers={"Authorization": f"Bearer {c2_tok}"}).status_code == 403
    assert client.post(
        f"/api/v1/tickets/{tid}/messages",
        headers={"Authorization": f"Bearer {c2_tok}"},
        json={"text": "Snooping"},
    ).status_code == 403


def test_16_disabled_account_access_blocked(client: TestClient):
    admin = _register(client, "org_admin", org_name=f"DisOrg-{uuid.uuid4().hex[:5]}")
    em = f"disabled_{uuid.uuid4().hex[:6]}@dis.io"
    created = client.post(
        "/api/v1/admin/users",
        headers=admin["headers"],
        json={"full_name": "Temp Staff", "email": em, "password": "StaffPassword#1", "role": "support_agent"},
    )
    assert created.status_code == 201
    uid = created.json()["id"]

    login_res = client.post("/api/v1/auth/login", json={"email": em, "password": "StaffPassword#1"})
    assert login_res.status_code == 200
    staff_token = login_res.json()["access_token"]

    # Admin deactivates account
    deact = client.put(f"/api/v1/admin/users/{uid}", headers=admin["headers"], json={"is_active": False})
    assert deact.status_code == 200

    # Existing token and new login are both rejected (403)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {staff_token}"}).status_code == 403
    assert client.post("/api/v1/auth/login", json={"email": em, "password": "StaffPassword#1"}).status_code == 403


def test_17_rate_limit_and_brute_force_lockout(client: TestClient):
    # A) Brute-force lockout after 5 failed password attempts
    acct = _register(client, "customer", org_name=f"LockOrg-{uuid.uuid4().hex[:5]}")
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": acct["email"], "password": "WrongPassword!0"})
        assert r.status_code == 401
    # 6th attempt even with correct password is locked (423)
    locked = client.post("/api/v1/auth/login", json={"email": acct["email"], "password": acct["password"]})
    assert locked.status_code == 423

    # B) RateLimitMiddleware returns 429 when threshold exceeded
    mini_app = FastAPI()
    mini_app.add_middleware(RateLimitMiddleware, max_requests_per_minute=3)

    @mini_app.get("/ping")
    def ping():
        return {"ok": True}

    with TestClient(mini_app) as mc:
        assert mc.get("/ping").status_code == 200
        assert mc.get("/ping").status_code == 200
        assert mc.get("/ping").status_code == 200
        assert mc.get("/ping").status_code == 429


def test_18_session_remote_revocation(client: TestClient):
    acct = _register(client, "org_admin", org_name=f"SessOrg-{uuid.uuid4().hex[:5]}")
    sessions = client.get("/api/v1/auth/sessions", headers=acct["headers"])
    assert sessions.status_code == 200
    assert any(s["session_id"] == acct["session_id"] for s in sessions.json())

    # Remotely revoke session
    rev = client.delete(f"/api/v1/auth/sessions/{acct['session_id']}", headers=acct["headers"])
    assert rev.status_code == 200

    # Access token tied to that revoked session is immediately rejected (401)
    assert client.get("/api/v1/auth/me", headers=acct["headers"]).status_code == 401
