# PropertyOps AI — Workflow Execution Model (Phase 6)

## Execution Lifecycle
1. **Validation:** Every workflow is validated via `validate_workflow_graph()` before save and execution (`input` and `end` nodes required, no self-loops, max 30 nodes, zero prohibited code patterns).
2. **Idempotency & Duplicate Event Protection:**
   - Supplying `idempotency_key` returns the existing `WorkflowExecution` for `(organization_id, workflow_id, idempotency_key)`.
   - Supplying `event_key` checks the unique `(organization_id, event_key)` constraint on `workflow_events` and prevents duplicate event runs.
3. **Execution Modes:**
   - **Synchronous:** `POST /api/v1/workflows/{id}/execute` runs immediately and returns full `steps` and `output_json`.
   - **Background Non-Blocking:** `async_mode: true` persists a `queued` execution and dispatches `execute_workflow_background` via FastAPI `BackgroundTasks`.
   - **Scheduled:** Supplying a future `scheduled_for` timestamp persists a `scheduled` execution and `WorkflowSchedule` record.
4. **Retries, Timeouts & Limits:**
   - Bounded to `MAX_STEPS_PER_EXECUTION = 40` to eliminate infinite loops.
   - Configurable `max_retries` (0–5) per node and `timeout_seconds` (1–300s) per run.
   - `POST /api/v1/workflow-executions/{id}/cancel` cancels active/scheduled runs.
   - `POST /api/v1/workflow-executions/{id}/retry` re-executes failed/cancelled runs against the latest workflow version and increments `retry_count`.

## Five Production Business Workflows
1. **Property Maintenance Management (`property-maintenance-management`):** Validates request -> Maintenance Triage AI Agent -> Condition (high/critical urgency or cost > \$2,500) -> Human Approval Gate OR Standard Notification Prep -> End.
2. **AI Customer Support (`ai-customer-support`):** Validates question -> Phase 4 RAG Retrieval -> Customer Support AI Agent -> Citation check -> Response or Escalation Notification Prep -> End.
3. **Document Intelligence (`document-intelligence`):** Validates upload metadata -> Phase 4 RAG Retrieval -> Transform verification summary -> End.
4. **Property Management Onboarding (`property-management-onboarding`):** Validates property fields -> Phase 4 RAG compliance check -> Transform onboarding summary -> Notification Prep -> End.
5. **Business Reporting Automation (`business-reporting-automation`):** Validates request -> Reporting AI Agent (RBAC-enforced metrics) -> Transform executive summary -> End.
