# PropertyOps AI — Version-Controlled Grafana Dashboards (Phase 8)

All 6 enterprise Grafana dashboards are version-controlled under `monitoring/grafana/dashboards/`:

1. `application_dashboard.json` — Availability, total HTTP requests, 5xx errors, average API latency, requests by route & status.
2. `ai_llm_dashboard.json` — LLM request volume, input vs. output token consumption, estimated cumulative AI cost.
3. `agent_dashboard.json` — Multi-agent execution volume and token consumption.
4. `rag_dashboard.json` — RAG retrieval API traffic and endpoint latency.
5. `workflow_dashboard.json` — Workflow execution traffic and error rates.
6. `integration_dashboard.json` — Integration & webhook traffic and upstream 5xx failures.
