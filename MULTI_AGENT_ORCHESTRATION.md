# Multi-Agent Orchestration — PropertyOps AI (Phase 5)

## Architecture (`backend/app/services/orchestrator/`)

```
Enterprise Directive (POST /api/v1/agents/orchestrate)
    ↓
Node 1: Security & Prompt-Injection Guardrail (blocks instruction overrides)
    ↓
Node 2: Supervisor Planner (decomposes directive across 1–5 specialist agents)
    ↓
Node 3: Specialist Agent Execution + Tenant-Scoped Tool Calls
  - Customer Support Agent → list_open_tickets
  - Knowledge Retrieval Agent → search_knowledge_base (Phase 4 Hybrid RAG)
  - Workflow Automation Agent → evaluate_workflow_gates + create_approval_gate (HITL)
  - Integration Agent → check_integration_health
  - Reporting Agent → query_portfolio_kpis
    ↓
Node 4: Executive Synthesizer + Audit Logging + Execution Trace Persistence
```

## Security & Governance
- Every tool strictly filters by `organization_id == current_user.organization_id` (verified by cross-tenant isolation tests).
- Orchestration requires `agents.manage` RBAC permission (`403` for unauthorized roles).
- Directives involving spend exceeding the organization's `ai_auto_approve_threshold` or explicit approval routing automatically create an audited `ApprovalRequest` in the Approval Centre and transition status to `awaiting_approval`.
