import os
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.main import app


def get_auth_headers(client: TestClient) -> dict:
    resp = client.post(
        "/api/auth/login",
        json={"email": "admin@propertyops.ai", "password": "Admin@123"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_full_api_suite():
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "healthy"

        # 2. Auth login & /me
        headers = get_auth_headers(client)
        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == "admin@propertyops.ai"

        # 3. Dashboard overview
        dash = client.get("/api/dashboard/overview", headers=headers)
        assert dash.status_code == 200
        assert dash.json()["kpis"]["total_customers"] >= 1
        assert dash.json()["kpis"]["total_properties"] >= 1

        # 4. Customers CRUD + Search + Pagination
        cust_list = client.get("/api/customers?page=1&page_size=5", headers=headers)
        assert cust_list.status_code == 200
        assert "items" in cust_list.json()

        created = client.post(
            "/api/customers",
            headers=headers,
            json={
                "name": "Test Exec",
                "company": "Summit Capital Test",
                "email": "exec@summittest.example",
                "segment": "Enterprise",
                "tier": "Platinum",
                "portfolio_value": 12500000,
            },
        )
        assert created.status_code == 201
        cid = created.json()["id"]
        assert client.put(f"/api/customers/{cid}", headers=headers, json={"status": "onboarding"}).status_code == 200
        assert client.delete(f"/api/customers/{cid}", headers=headers).status_code == 200

        # 5. Properties
        assert client.get("/api/properties", headers=headers).status_code == 200

        # 6. Knowledge Base upload & RAG search
        upload = client.post(
            "/api/knowledge/upload",
            headers=headers,
            data={"title": "Roof Safety SOP", "category": "SOP & Operations"},
            files={"file": ("roof_safety.txt", b"All roof inspections require harness tie-off and 2-person buddy protocol.", "text/plain")},
        )
        assert upload.status_code == 201
        doc_id = upload.json()["id"]
        search = client.get("/api/knowledge/search?query=harness+roof+inspection", headers=headers)
        assert search.status_code == 200
        assert search.json()["count"] >= 1
        assert client.delete(f"/api/knowledge/{doc_id}", headers=headers).status_code == 200

        # 7. AI Assistant chat with citations
        chat = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"message": "What is the SLA for critical HVAC incidents?"},
        )
        assert chat.status_code == 200
        assert len(chat.json()["reply"]["citations"]) >= 1

        # 8. AI Agents list & execute
        agents = client.get("/api/agents", headers=headers)
        assert agents.status_code == 200
        assert len(agents.json()["agents"]) == 5
        agent_id = agents.json()["agents"][0]["id"]
        exec_res = client.post(
            f"/api/agents/{agent_id}/execute",
            headers=headers,
            json={"task_input": "Check critical maintenance SLA compliance"},
        )
        assert exec_res.status_code == 200
        assert exec_res.json()["execution"]["status"] == "completed"

        # 9. Workflows, Approvals, Maintenance, Integrations, Analytics, Admin
        assert client.get("/api/workflows", headers=headers).status_code == 200
        assert client.get("/api/approvals", headers=headers).status_code == 200
        assert client.get("/api/maintenance", headers=headers).status_code == 200
        assert client.get("/api/integrations", headers=headers).status_code == 200
        assert client.get("/api/analytics/overview", headers=headers).status_code == 200
        assert client.get("/api/analytics/export?report_type=portfolio", headers=headers).status_code == 200
        assert client.get("/api/admin/users", headers=headers).status_code == 200
        assert client.get("/api/admin/roles", headers=headers).status_code == 200
        assert client.get("/api/admin/organization", headers=headers).status_code == 200
        assert client.get("/api/admin/audit-logs", headers=headers).status_code == 200
