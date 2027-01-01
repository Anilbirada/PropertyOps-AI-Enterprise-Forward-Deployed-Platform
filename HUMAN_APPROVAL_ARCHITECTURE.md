# PropertyOps AI — Human-in-the-Loop Approval Architecture (Phase 7)

## Lifecycle Architecture
```mermaid
flowchart TD
    WF["AI Agent / Phase 6 Workflow"] --> PROP["Prepare Proposed Action"]
    PROP --> REQ["Create ApprovalRequest + Assignment + Notification"]
    REQ --> REV["Authorized Human Reviewer (Approval Centre)"]
    REV -->|"APPROVE"| AUTH["Backend RBAC + Separation of Duties + Expiry Check"]
    AUTH --> INT["Execute Authorized Integration (Idempotent)"]
    INT --> RESUME["Resume Paused WorkflowExecution -> completed"]
    RESUME --> AUD["Record ApprovalHistory + ExternalOperationRecord + AuditLog"]
    REV -->|"REJECT"| STOP["Stop Action + Mark WorkflowExecution rejected"]
    REV -->|"REQUEST INFO"| INFO["Set status=info_requested + Add Comment"]
```

## Core Components
- **Approval Engine:** `backend/app/services/approvals/engine.py`
- **Workflow Pause/Resume Hook:** `backend/app/services/workflow_engine/runner.py` (`approval_required` node creates a linked `ApprovalRequest` and sets `WorkflowExecution.approval_id`). Approving via `POST /api/v1/approvals/{id}/approve` automatically executes any linked integration action and resumes the paused workflow with an `approval_resume` step and audit log.
- **Database Tables:** `approval_requests` (extended), `approval_policies`, `approval_assignments`, `approval_comments`, `approval_history`, `approval_delegations` (Alembic revision `c9d4e8a2b105` with PostgreSQL RLS).
- **Frontend UI:** `frontend/src/app/(platform)/approvals/page.tsx` — Approval Dashboard KPIs, searchable/filterable queue & history, Governance Policies tab, and Approval Detail/Decision modal with sensitive-action confirmation.
