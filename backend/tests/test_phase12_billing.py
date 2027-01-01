"""
Phase 12 Comprehensive SaaS Productization, Subscriptions, Payments (Sandbox),
Webhooks, Metering, Entitlements, Invoices & Cross-Organization Isolation Test Suite.
"""
import json
import os
import sys
import uuid
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.main import app
from app.services.billing.engine import compute_payment_signature


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register(client: TestClient, role: str = "org_admin"):
    uid = uuid.uuid4().hex[:8]
    r = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"P12 {role} {uid}",
            "email": f"p12_{role}_{uid}@propertyops-p12.io",
            "password": "Billing#2026",
            "role": role,
            "organization_name": f"SaaSOrg-{uid}",
        },
    )
    assert r.status_code == 201, r.text
    d = r.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


def test_01_to_10_and_16_to_20_subscription_lifecycle_payments_and_invoices(client: TestClient):
    org_a = _register(client, role="org_admin")
    org_b = _register(client, role="org_admin")
    ha, hb = org_a["headers"], org_b["headers"]

    # 2. Plans seeded & configurable
    plans = client.get("/api/v1/billing/plans").json()["plans"]
    assert len(plans) == 4
    slugs = [p["slug"] for p in plans]
    assert slugs == ["starter", "professional", "business", "enterprise"]

    # 1 & 3. Default trial subscription started automatically
    sub0 = client.get("/api/v1/billing/subscription", headers=ha).json()
    assert sub0["status"] == "trial" and sub0["plan_slug"] == "starter" and sub0["simulated"] is True

    # 14 & 15. Starter entitlement blocks enterprise_integrations feature
    ent_starter = client.get("/api/v1/billing/entitlements/enterprise_integrations", headers=ha).json()
    assert ent_starter["allowed"] is False

    # 4 & 9. Activate Starter -> sandbox payment succeeds -> invoice generated
    act = client.post(
        "/api/v1/billing/subscriptions",
        headers=ha,
        json={"plan_slug": "starter", "billing_cycle": "monthly", "provider": "stripe", "idempotency_key": f"act-{uuid.uuid4().hex[:8]}"},
    )
    assert act.status_code == 201, act.text
    assert act.json()["subscription_status"] == "active"
    assert act.json()["payment"]["simulated"] is True

    # 6. Upgrade to Business -> unlocks enterprise_integrations
    upg = client.post(
        "/api/v1/billing/subscriptions/upgrade",
        headers=ha,
        json={"plan_slug": "business", "billing_cycle": "monthly", "provider": "stripe", "idempotency_key": f"upg-{uuid.uuid4().hex[:8]}"},
    )
    assert upg.status_code == 200 and upg.json()["plan_slug"] == "business"
    assert client.get("/api/v1/billing/entitlements/enterprise_integrations", headers=ha).json()["allowed"] is True

    # 16 & 17 & 18. Invoices list, download & cross-org isolation
    invs = client.get("/api/v1/billing/invoices", headers=ha).json()["invoices"]
    assert len(invs) >= 2
    inv_id = invs[0]["id"]
    dl = client.get(f"/api/v1/billing/invoices/{inv_id}/download", headers=ha)
    assert dl.status_code == 200 and "SANDBOX" in dl.text
    assert client.get(f"/api/v1/billing/invoices/{inv_id}/download", headers=hb).status_code == 404

    # 5 & 10. Failed renewal payment sets past_due gracefully
    fail_renew = client.post(
        "/api/v1/billing/subscriptions/renew",
        headers=ha,
        json={"provider": "stripe", "idempotency_key": f"fail-{uuid.uuid4().hex[:8]}", "simulate_failure": True},
    )
    assert fail_renew.status_code == 200
    assert fail_renew.json()["payment"]["status"] == "failed"
    assert fail_renew.json()["subscription_status"] == "past_due"

    # 7 & 8. Downgrade & Cancel
    assert client.post("/api/v1/billing/subscriptions/downgrade", headers=ha, json={"plan_slug": "professional"}).status_code == 200
    assert client.post("/api/v1/billing/subscriptions/cancel", headers=ha).json()["subscription_status"] == "cancelled"

    # 19. Suspended organization blocked by entitlement engine
    assert client.post("/api/v1/billing/subscriptions/suspend", headers=ha).json()["subscription_status"] == "suspended"
    assert client.get("/api/v1/billing/entitlements/max_users", headers=ha).json()["allowed"] is False


def test_11_12_13_webhooks_metering_and_super_admin_access(client: TestClient):
    org = _register(client, role="org_admin")
    h = org["headers"]

    # 13. Usage metering with duplicate event prevention
    evt_key = f"usage-{uuid.uuid4().hex[:8]}"
    u1 = client.post(
        "/api/v1/billing/usage/record",
        headers=h,
        json={"event_id": evt_key, "metric_name": "rag_query", "quantity": 5, "provider_cost_usd": 0.001, "commercial_charge_usd": 0.005},
    )
    u2 = client.post(
        "/api/v1/billing/usage/record",
        headers=h,
        json={"event_id": evt_key, "metric_name": "rag_query", "quantity": 5},
    )
    assert u1.status_code == 201 and u1.json()["duplicate_prevented"] is False
    assert u2.status_code == 201 and u2.json()["duplicate_prevented"] is True

    usage = client.get("/api/v1/billing/usage", headers=h).json()
    assert any(m["metric_name"] == "rag_query" and m["total_quantity"] == 5 for m in usage["metered_metrics"])

    # 11 & 12. Payment webhook HMAC signature & replay protection
    payload = {"event_id": f"pay_evt_{uuid.uuid4().hex[:8]}", "event_type": "payment.succeeded"}
    raw = json.dumps(payload).encode("utf-8")
    assert client.post("/api/v1/webhooks/payments/stripe", content=raw, headers={"X-Payment-Signature": "sha256=bad"}).status_code == 401
    sig = compute_payment_signature("stripe", raw)
    assert client.post("/api/v1/webhooks/payments/stripe", content=raw, headers={"X-Payment-Signature": sig}).status_code == 200
    assert client.post("/api/v1/webhooks/payments/stripe", content=raw, headers={"X-Payment-Signature": sig}).status_code == 409

    # Platform Super Admin billing endpoints blocked for normal org_admin (403)
    assert client.get("/api/v1/admin/revenue", headers=h).status_code == 403
    assert client.get("/api/v1/admin/subscriptions", headers=h).status_code == 403
