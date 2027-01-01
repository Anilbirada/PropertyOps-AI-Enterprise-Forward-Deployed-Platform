# PropertyOps AI — Workflow Testing & Verification (Phase 6)

## Automated Test Suite
- Location: `backend/tests/test_phase6_workflows.py`
- Executed together with Phases 2–5 (`pytest tests/ -v`) to verify zero regressions.

## Verified Test Scenarios (20 Core Scenarios + 5 Business Workflows)
1. Workflow creation (`POST /api/v1/workflows`)
2. Workflow updates (`PUT /api/v1/workflows/{id}`)
3. Workflow deletion (`DELETE /api/v1/workflows/{id}`)
4. Workflow validation (valid graph, missing `input`/`end`, code-injection pattern rejection)
5. Sequential execution (`input` -> `transform` -> `end`)
6. Conditional execution (`AND` / `OR` operators)
7. Branching (`true` / `false` path routing)
8. AI Agent node (Phase 5 LangGraph orchestrator + `agent_execution_id` linkage)
9. RAG Retrieval node (Phase 4 hybrid RAG + citations)
10. Data transformation node (field mapping & interpolation)
11. Scheduled execution (`scheduled_for` -> `status="scheduled"` + `WorkflowSchedule`)
12. Retry handling (`max_retries` + `/retry` endpoint incrementing `retry_count`)
13. Timeout handling (`timeout_seconds` enforcement)
14. Workflow cancellation (`/cancel` -> `status="cancelled"`)
15. Execution persistence (`GET /api/v1/workflow-executions/{id}` steps & logs)
16. Version management (`GET /api/v1/workflows/{id}/versions`)
17. Duplicate trigger/event prevention (`event_key` deduplication)
18. Unauthorized workflow execution (`401` & `403` RBAC checks)
19. Cross-organization tenant isolation (`404` across orgs)
20. Failure recovery (fixing workflow definition and retrying failed execution -> `completed`)
21. End-to-end execution of all 5 production business workflow templates.

## Frontend Verification
- TypeScript check (`npx.cmd tsc --noEmit`) and production build (`npm.cmd run build`) verify all 21 Next.js routes including the React Flow Visual Workflow Studio (`/workflows`).
