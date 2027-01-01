# PropertyOps AI — Workflow Engine Architecture (Phase 6)

## 1. Architectural Overview

The Phase 6 Enterprise Workflow Automation Engine connects PropertyOps AI's Phase 4 RAG Document Intelligence pipeline, Phase 5 LangGraph Multi-Agent Orchestrator, and core multi-tenant operational modules into a deterministic, auditable DAG execution engine.

```mermaid
flowchart TD
    T["Workflow Trigger (Manual / Scheduled / Event)"] --> V["Input & Graph Validator"]
    V --> E["Workflow Execution Engine (runner.py)"]
    E --> N["Node Dispatcher (nodes.py)"]
    N --> A["AI Agent Node (Phase 5 LangGraph)"]
    N --> R["RAG Retrieval Node (Phase 4 Hybrid RAG)"]
    N --> C["Condition Node (Safe AND/OR Evaluator)"]
    N --> TR["Transform / Delay / Notification Prep"]
    N --> AP["Human Approval Contract (Pause -> Phase 7)"]
    A --> NEXT["Edge & Branch Selector"]
    R --> NEXT
    C --> NEXT
    TR --> NEXT
    NEXT -->|"More Nodes"| N
    NEXT -->|"End Node"| END["Execution Persistence & Audit Logs"]
```

## 2. Core Modules

| Module | Path | Responsibility |
|---|---|---|
| Graph Validator | `backend/app/services/workflow_engine/validator.py` | Validates trigger types, node types, DAG integrity, max node limits (30), and blocks code-injection patterns (`eval`, `exec`, `__import__`, `os.system`, `subprocess`). |
| Condition Evaluator | `backend/app/services/workflow_engine/conditions.py` | Safe structured rule evaluator supporting `AND`/`OR` combinators and `==`, `!=`, `>`, `>=`, `<`, `<=`, `contains`, `in`, `exists` with zero dynamic code execution. |
| Node Library | `backend/app/services/workflow_engine/nodes.py` | Implements all 9 reusable enterprise workflow node types with RBAC and tenant isolation. |
| Execution Runner | `backend/app/services/workflow_engine/runner.py` | Executes sequential, conditional, branching, scheduled, and background workflows with retries, timeouts, cancellation, idempotency, duplicate event protection, and step/log persistence. |
| Business Templates | `backend/app/services/workflow_engine/templates.py` | Provides 5 ready-to-run real enterprise workflows with React Flow canvas coordinates. |
| REST API Router | `backend/app/api/v1/workflows.py` | Exposes `/api/v1/workflows/*` and `/api/v1/workflow-executions/*` with `workflows.view` / `workflows.manage` RBAC. |
| Visual Workflow Studio | `frontend/src/app/(platform)/workflows/page.tsx` | React Flow (`@xyflow/react`) visual builder, KPI dashboard, template loader, execution monitor, and step timeline inspector. |

## 3. Strict Phase 6 Boundaries
- **No Arbitrary Code Execution:** Workflow definitions are strictly declarative JSON graphs; Python/shell expressions are rejected at validation time.
- **No External Integration Dispatch:** `notification_prep` validates recipients and produces a structured payload marked `pending_integration: true`, `dispatched_externally: false`.
- **Approval Pause Contract Only:** `approval_required` pauses execution with `status="awaiting_approval"` and stores the approval contract for Phase 7 Approval Centre resumption.
