# Multi-Agent Architecture — PropertyOps AI (Phase 5)

## Architecture Diagram

```
User Request (POST /api/v1/agents/chat)
        │
        ▼
Request Understanding & Prompt-Injection Guardrail
        │
        ▼
Supervisor / Router Agent
        │
        ├──► Customer Support Agent ──(needs triage?)──► Maintenance Triage Agent
        │                                                       │
        ├──► Knowledge Retrieval Agent (Phase 4 Hybrid RAG) ────┤
        ├──► Maintenance Triage Agent (Draft-Only) ─────────────┤
        ├──► Reporting Agent (Safe Aggregation, No Raw SQL) ────┤
        └──► Integration Assistant (Read-Only Capabilities) ────┤
                                                                ▼
                                                    Response Validation & Telemetry
                                                                │
                                                                ▼
                                                         Final Response
```

## Design Principles
- **Controlled Multi-Agent Routing:** The Supervisor selects the optimal specialist agent and only triggers a single bounded handoff (`Customer Support → Maintenance Triage`) when required, preventing infinite loops.
- **Read-Only / Draft-Only Safety (Phase 5):** Agents retrieve authorized tenant data and prepare structured drafts (`prepare_ticket_draft`, `generate_support_summary`) without automatically executing sensitive writes, dispatching vendors, or calling external APIs.
- **Reuses Phase 1–4 Foundations:** Connects directly to Phase 4 Hybrid RAG, Phase 3 Argon2id/JWT/RBAC/RLS, and Phase 2 PostgreSQL/Alembic.
