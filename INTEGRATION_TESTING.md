# PropertyOps AI — Governance & Integration Testing (Phase 7)

## Automated Test Suite
- Backend Pytest Suite: `backend/tests/test_phase7_governance_integrations.py` (executed alongside Phases 2–6 via `pytest tests/ -v`).
- Frontend Verification: `npm.cmd run build` (21/21 Next.js routes compiled cleanly including `/approvals` and `/integrations`).

## All 20 Verified Scenarios
1. Approval creation (`POST /api/v1/approvals`)
2. Approval assignment persistence (`approval_assignments`)
3. Authorized approval execution (`POST /api/v1/approvals/{id}/approve`)
4. Approval rejection (`POST /api/v1/approvals/{id}/reject`)
5. Duplicate approval prevention (`400 Bad Request`)
6. Approval expiration enforcement (`409 Conflict`)
7. Unauthorized approval attempts (`403 Forbidden` for customer/support roles)
8. Separation of duties / self-approval blocked (`403 Forbidden`)
9. Workflow pause at `approval_required` node (`status="awaiting_approval"`)
10. Workflow resume after human approval (`status="completed"`, `approval_resume` step)
11. Sandbox integration connection testing (`ok: true`, `simulated: true`)
12. Invalid credentials rejection (`ok: false`, `status: "degraded"`)
13. External API permanent failure handling (`502` + failed execution log)
14. Integration retry recovery (`retry_count == 2` on transient failures)
15. Duplicate external operation prevention (`duplicate_prevented: true`)
16. Webhook HMAC-SHA256 validation (`401` invalid, `200` valid)
17. Webhook replay protection (`409 Conflict` on duplicate `event_id`)
18. Cross-organization tenant isolation (`404 Not Found` across orgs)
19. Encrypted credential vault security (`v1:` envelope in DB, `****last4` in API)
20. End-to-end maintenance approval workflow (Maintenance Triage Agent -> Pause -> Approve -> ERP Sandbox Work Order -> Workflow Resume -> Audit Trail).
