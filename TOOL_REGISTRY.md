# Agent Tool Registry — PropertyOps AI (Phase 5)

Implemented in `backend/app/services/orchestrator/tools.py`. Every tool enforces **current-user RBAC permissions**, **organization_id tenant isolation**, execution timing, and audit persistence in `agent_tool_calls`.

| Tool Name | Mode | Required Permission | Purpose |
|---|---|---|---|
| `search_knowledge_base` | Read-Only | `knowledge.view` | Runs Phase 4 hybrid RAG retrieval with citations. |
| `get_document_details` | Read-Only | `knowledge.view` | Retrieves authorized document metadata. |
| `get_authorized_properties` | Read-Only | `properties.view` | Lists tenant-scoped properties and occupancy. |
| `get_authorized_customers` | Read-Only | `customers.view` | Lists tenant-scoped enterprise customers. |
| `search_maintenance_tickets` | Read-Only | `tickets.view` | Searches authorized tickets (customer role scoped to own tickets). |
| `get_permitted_analytics` | Read-Only | `analytics.view` | Computes live portfolio KPIs (no arbitrary SQL). |
| `check_integration_capabilities` | Read-Only | `integrations.view` | Inspects connected vs. unavailable connectors. |
| `prepare_ticket_draft` | Draft-Only | `tickets.create` | Produces validated ticket draft JSON without DB writes. |
| `generate_support_summary` | Draft-Only | `tickets.view` | Produces structured support/escalation summary JSON. |
