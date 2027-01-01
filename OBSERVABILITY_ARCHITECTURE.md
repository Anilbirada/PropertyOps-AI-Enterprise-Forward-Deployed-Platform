# PropertyOps AI — Enterprise Observability Architecture (Phase 8)

## End-to-End Telemetry Pipeline
```mermaid
flowchart TD
    REQ["User / API Request"] --> MW["TelemetryMiddleware (X-Trace-ID + Latency + Status)"]
    MW --> PROM["Prometheus Registry (/metrics)"]
    MW --> LG["Phase 5 LangGraph Orchestrator"]
    LG --> TRACE["Langfuse Bridge & MonitoringTrace (Masked)"]
    MW --> RAG["Phase 4 RAG & Phase 8 Evaluator"]
    RAG --> EVAL["AIEvaluationRun / AIEvaluationResult"]
    MW --> WF["Phase 6 Workflows & Phase 7 Integrations"]
    TRACE --> ALERT["Alerting & Incident Engine (Deduplicated)"]
    PROM --> GRAF["Grafana Dashboards (6 Versioned JSONs)"]
    EVAL --> UI["Frontend Observability Centre (/observability)"]
    ALERT --> UI
```

## Core Instrumentation Components
- **Telemetry & Prometheus Metrics:** `backend/app/services/observability/metrics.py` (`TelemetryMiddleware`, `GET /metrics`)
- **Langfuse Bridge & Cost Calculator:** `backend/app/services/observability/langfuse_bridge.py`
- **Sensitive-Data Masking:** `backend/app/services/observability/masking.py`
- **Automated RAG & Quality Evaluator:** `backend/app/services/observability/evaluator.py`
- **Alerting & Incident Deduplication:** `backend/app/services/observability/alerts.py`
- **REST APIs:** `backend/app/api/v1/observability.py` + `GET /api/v1/health/dependencies`
- **Frontend Monitoring Module:** `frontend/src/app/(platform)/observability/page.tsx`
