# PropertyOps AI — Workflow Security Architecture (Phase 6)

## Security Controls Implemented
1. **RBAC Enforcement:** Every endpoint is guarded by `require_permissions("workflows.view")` or `require_permissions("workflows.manage")`. Customers and unauthorized roles receive `403 Forbidden`; unauthenticated requests receive `401 Unauthorized`.
2. **Strict Multi-Tenant Isolation:** All workflow queries, executions, steps, logs, events, and versions filter by `current_user.organization_id`. Cross-organization access attempts return `404 Not Found` (preventing resource enumeration and IDOR). PostgreSQL RLS policies are applied to all 8 new tables in migration `e4b91d7c3f82`.
3. **Zero Arbitrary Code Execution (Workflow Injection Defense):**
   - `validator.py` rejects any node configuration containing `eval(`, `exec(`, `__import__`, `os.system`, or `subprocess`.
   - `conditions.py` evaluates structured JSON rules without `eval()`.
4. **Bounded Execution & DoS Protection:**
   - Maximum 30 nodes per workflow (`MAX_NODES_PER_WORKFLOW`).
   - Self-loops rejected at validation time.
   - Maximum 40 executed steps per run (`MAX_STEPS_PER_EXECUTION`) and configurable execution timeouts (`timeout_seconds`).
5. **AI Agent Permission Inheritance:** `ai_agent` and `rag_retrieval` nodes execute strictly under the authenticated caller's `User` object, inheriting all Phase 3–5 RBAC and organization boundaries.
6. **Non-Destructive Phase 6 Boundary:** External integrations and notifications are never dispatched automatically (`pending_integration: true`), and high-risk actions pause at `approval_required` (`awaiting_approval`).
7. **Full Audit Trail:** Creation, updates, activation/deactivation, deletion, execution, scheduling, cancellation, and retries are recorded in `audit_logs`.
