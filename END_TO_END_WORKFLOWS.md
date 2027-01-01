# PropertyOps AI — End-to-End Business Workflows (Phase 10)

All five core enterprise business workflows are implemented and verified end-to-end in `backend/tests/test_phase10_e2e_launch.py`:

1. **Customer Maintenance Request:**
   Intake -> Maintenance Triage AI Agent -> Phase 4 RAG SLA Retrieval -> Pause at `approval_required` -> Manager Approval (separation of duties enforced) -> Authorized ERP Sandbox Work Order -> Workflow Resume (`approval_resume` step) -> Audit & Trace Recorded.
2. **Enterprise Document Intelligence:**
   Admin Upload -> Validation & Extraction -> Chunking & 384-dim Embedding -> Storage -> RAG Q&A with Page Citations -> Automated Evaluation Run (`ai_evaluation_runs`) -> Telemetry Trace Recorded.
3. **AI Customer Support:**
   Customer Question -> LangGraph Supervisor Router -> Knowledge/Support Agent -> Grounded Citation Verification -> Conversation Memory & Trace History Persisted.
4. **Business Reporting:**
   Authorized Manager Request -> RBAC Validation (`analytics.view`) -> Reporting Agent (real DB metrics, zero arbitrary SQL) -> Structured Summary -> LLM Usage & Cost Recorded.
5. **Integration & Approval:**
   Proposed External Operation -> Permission Validation -> Approval Request -> Authorized Review -> Approved Connector Execution (`SBX-EMAIL-*` with idempotency key) -> External Response Verified -> Audit History Updated.
