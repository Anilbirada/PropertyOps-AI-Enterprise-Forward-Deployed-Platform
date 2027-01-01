"""
Phase 8 Comprehensive Observability, AI Evaluation, Cost, Alerting & Reliability Test Suite.
Covers all 20 required Phase 8 scenarios with real backend instrumentation (no fabricated scores).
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
            "full_name": f"Obs {role} {uid}",
            "email": f"obs_{role}_{uid}@propertyops-obs.io",
            "password": "Observe#2026",
            "role": role,
            "organization_name": org_name or f"ObsOrg-{uid}",
        },
    )
    assert r.status_code == 201, r.text
    d = r.json()
    return {"headers": {"Authorization": f"Bearer {d['access_token']}"}, "user": d["user"]}


# ---------------------------------------------------------------------------
# 1, 2, 3, 7, 8, 15, 16, 19: LLM & LangGraph Tracing, Cost, Masking, Exporter Fallback
# ---------------------------------------------------------------------------
def test_01_02_03_07_08_15_16_19_tracing_cost_masking_and_agents(client: TestClient):
    org = _register(client, role="org_admin")
    h = org["headers"]

    # 2 & 3. Run real LangGraph multi-agent chat -> auto-records LangGraph trace & agent profile
    tid = f"tr-e2e-{uuid.uuid4().hex[:10]}"
    chat = client.post(
        "/api/v1/agents/chat",
        headers=h,
        json={"message": "Generate portfolio occupancy and open ticket summary", "thread_id": tid},
    )
    assert chat.status_code == 200, chat.text

    # 15. Correlated trace lookup by trace_id
    tr_detail = client.get(f"/api/v1/observability/traces/{tid}", headers=h)
    assert tr_detail.status_code == 200, tr_detail.text
    assert tr_detail.json()["span_count"] >= 1
    assert tr_detail.json()["spans"][0]["span_type"] == "langgraph"

    # 1, 7, 8, 16, 19. Record LLM trace with sensitive data + simulated monitoring exporter failure
    llm_tr = client.post(
        "/api/v1/observability/traces",
        headers=h,
        json={
            "trace_id": tid,
            "span_type": "llm",
            "name": "openai.chat.completions",
            "provider": "openai",
            "model_name": "gpt-4o-mini",
            "prompt_version": "v2.1",
            "input_tokens": 1000,
            "output_tokens": 500,
            "duration_ms": 240,
            "metadata": {
                "api_key": "sk-secret-do-not-log-1234567890",
                "password": "MySecretPassword!",
                "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.secret",
                "note": "Contact tenant alice@example.com with sk-anotherkey999999",
            },
            "simulate_exporter_failure": True,
        },
    )
    assert llm_tr.status_code == 201, llm_tr.text
    lt = llm_tr.json()
    # 8. Verified cost calculation: 1k * 0.00015 + 0.5k * 0.00060 = 0.00045
    assert lt["estimated_cost_usd"] == pytest.approx(0.00045, rel=1e-3)
    # 16. Sensitive-data masking verified
    meta_str = str(lt["masked_metadata"])
    assert "sk-secret-do-not-log" not in meta_str
    assert "MySecretPassword!" not in meta_str
    assert "eyJhbGciOiJIUzI1NiJ9" not in meta_str
    assert "[REDACTED]" in meta_str
    # 19. Graceful exporter failure fallback recorded without failing request
    assert "exporter_fallback" in lt["masked_metadata"]

    # 2. Agent performance profiles reflect real executions
    ag = client.get("/api/v1/observability/agents", headers=h)
    assert ag.status_code == 200
    assert any(a["total_executions"] >= 1 for a in ag.json()["agents"])

    # 7 & 8. Cost report shows real tokens, estimated disclaimer & pricing catalog
    cost = client.get("/api/v1/observability/costs", headers=h)
    assert cost.status_code == 200
    cd = cost.json()
    assert cd["is_estimated"] is True
    assert cd["total_tokens"] >= 1500
    assert cd["estimated_cost_usd"] >= 0.00045
    assert len(cd["pricing_catalog"]) >= 4


# ---------------------------------------------------------------------------
# 4, 5, 6: Automated RAG & Citation Evaluation + Human Feedback
# ---------------------------------------------------------------------------
def test_04_05_06_rag_evaluation_citations_and_feedback(client: TestClient):
    org = _register(client, role="org_admin")
    h = org["headers"]

    # 4 & 5. Run live RAG evaluation benchmark (standard, page citation, multi-doc, insufficient context)
    ev = client.post("/api/v1/observability/evaluations/run", headers=h)
    assert ev.status_code == 200, ev.text
    ed = ev.json()
    assert ed["total_cases"] == 4
    assert ed["passed_cases"] >= 3
    assert ed["avg_context_recall"] >= 0.75
    assert ed["avg_citation_accuracy"] >= 0.75
    assert ed["avg_groundedness"] >= 0.75

    # Inspect stored evaluation run & list
    runs = client.get("/api/v1/observability/evaluations", headers=h)
    assert runs.status_code == 200 and len(runs.json()["runs"]) >= 1
    det = client.get(f"/api/v1/observability/evaluations/{ed['run_id']}", headers=h)
    assert det.status_code == 200 and len(det.json()["results"]) == 4

    # 6. Human feedback submission (default authorized_for_training=False)
    fb = client.post(
        "/api/v1/observability/feedback",
        headers=h,
        json={
            "trace_id": "tr-feedback-001",
            "rating": "incorrect_citation",
            "comment": "Expected page 2 reference for HVAC clause.",
        },
    )
    assert fb.status_code == 201, fb.text
    assert fb.json()["authorized_for_training"] is False
    fb_list = client.get("/api/v1/observability/feedback", headers=h)
    assert fb_list.status_code == 200 and len(fb_list.json()["feedback"]) >= 1


# ---------------------------------------------------------------------------
# 9, 10, 11, 12, 18, 20: Prometheus /metrics, DB Health, Workflow/Integration Health & Overview
# ---------------------------------------------------------------------------
def test_09_10_11_12_18_20_metrics_dependencies_reliability_and_overview(client: TestClient):
    org = _register(client, role="org_admin")
    h = org["headers"]

    # 10. Database & dependency health check
    dep = client.get("/api/v1/health/dependencies")
    assert dep.status_code == 200
    assert dep.json()["database"]["healthy"] is True
    assert "X-Trace-ID" in dep.headers
    assert "X-Response-Time-Ms" in dep.headers

    # 9. Prometheus /metrics exposition format
    prom = client.get("/metrics")
    assert prom.status_code == 200
    assert "propertyops_http_requests_total" in prom.text
    assert "propertyops_llm_requests_total" in prom.text

    # 11. Workflow reliability metrics
    wf_rel = client.get("/api/v1/observability/workflows", headers=h)
    assert wf_rel.status_code == 200
    assert "success_rate_pct" in wf_rel.json()

    # 12. Integration health metrics
    client.get("/api/v1/integrations", headers=h)  # ensure seeded
    ih = client.get("/api/v1/observability/integrations", headers=h)
    assert ih.status_code == 200
    assert ih.json()["total_integrations"] >= 7

    # 18 & 20. System overview dashboard API integration
    ov = client.get("/api/v1/observability/overview", headers=h)
    assert ov.status_code == 200
    od = ov.json()
    assert od["database_healthy"] is True
    assert od["api_metrics"]["total_api_requests"] >= 1


# ---------------------------------------------------------------------------
# 13, 14, 17: Alerting, Fingerprint Deduplication & Cross-Org Access Control
# ---------------------------------------------------------------------------
def test_13_14_17_alerts_deduplication_and_tenant_isolation(client: TestClient):
    org_a = _register(client, role="org_admin")
    org_b = _register(client, role="org_admin")
    cust = _register(client, role="customer")

    # 17. Customer lacks analytics.view -> 403
    assert client.get("/api/v1/observability/overview", headers=cust["headers"]).status_code == 403

    # 13. Raise high-severity alert
    fp = f"fp-llm-timeout-{uuid.uuid4().hex[:6]}"
    a1 = client.post(
        "/api/v1/observability/alerts",
        headers=org_a["headers"],
        json={
            "category": "llm_provider_failure",
            "title": "LLM Provider Latency Spike",
            "message": "P95 latency exceeded 5000ms",
            "severity": "high",
            "service": "langgraph-orchestrator",
            "fingerprint": fp,
        },
    )
    assert a1.status_code == 201, a1.text
    assert a1.json()["deduplicated"] is False
    alert_id = a1.json()["id"]

    # 14. Duplicate alert storm prevented via fingerprint deduplication
    a2 = client.post(
        "/api/v1/observability/alerts",
        headers=org_a["headers"],
        json={
            "category": "llm_provider_failure",
            "title": "LLM Provider Latency Spike",
            "message": "P95 latency still elevated",
            "severity": "high",
            "service": "langgraph-orchestrator",
            "fingerprint": fp,
        },
    )
    assert a2.status_code == 201
    assert a2.json()["deduplicated"] is True
    assert a2.json()["id"] == alert_id
    assert a2.json()["occurrence_count"] == 2

    # 17. Cross-org isolation: Org B cannot acknowledge/resolve Org A's alert
    assert client.post(f"/api/v1/observability/alerts/{alert_id}/acknowledge", headers=org_b["headers"]).status_code == 404

    # Acknowledge & Resolve by Org A
    ack = client.post(f"/api/v1/observability/alerts/{alert_id}/acknowledge", headers=org_a["headers"])
    assert ack.status_code == 200 and ack.json()["status"] == "acknowledged"
    res = client.post(
        f"/api/v1/observability/alerts/{alert_id}/resolve",
        headers=org_a["headers"],
        json={"notes": "Switched to healthy model endpoint."},
    )
    assert res.status_code == 200 and res.json()["status"] == "resolved"
