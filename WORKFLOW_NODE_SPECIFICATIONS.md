# PropertyOps AI — Workflow Node Specifications (Phase 6)

All 9 reusable workflow nodes are implemented in `backend/app/services/workflow_engine/nodes.py` and strictly inherit the authenticated user's organization and RBAC permissions.

| # | Node Type | Purpose | Key Configuration Fields | Output Contract |
|---|---|---|---|---|
| 1 | `input` | Validates workflow entry payload and mandatory fields. | `required_fields: string[]` | `{ validated_input, required_fields_checked }` |
| 2 | `ai_agent` | Invokes a Phase 5 LangGraph specialist agent via `execute_langgraph_chat`. | `agent_slug`, `prompt_template`, `provider`, `model` | `{ selected_agent, response, structured_data, citations, tokens }` + `agent_execution_id` |
| 3 | `rag_retrieval` | Queries the Phase 4 hybrid RAG engine (`hybrid_retrieve`) scoped to the user's organization. | `query_template`, `top_k`, `mode`, `category`, `min_score` | `{ query, matched_count, citations[] }` |
| 4 | `condition` | Evaluates structured `AND`/`OR` rules safely (no `eval`). | `logic: "AND" \| "OR"`, `rules: [{ field, operator, value }]` | `{ matched: boolean, branch: "true" \| "false", evaluated_rules }` |
| 5 | `transform` | Maps and interpolates fields from `input.*` and `nodes.<id>.*` into structured output. | `mappings: Record<string, string>` | `{ transformed: Record<string, any> }` |
| 6 | `delay` | Computes and records scheduled resume intervals for delayed workflows. | `delay_seconds: number` | `{ delay_seconds, scheduled_resume_at }` |
| 7 | `notification_prep` | Validates recipient and prepares a structured notification payload without external sending. | `channel`, `recipient`, `subject`, `body` | `{ pending_integration: true, dispatched_externally: false, payload }` |
| 8 | `approval_required` | Pauses execution and persists the human approval contract (Phase 7 resume boundary). | `title`, `reason`, `required_role` | `{ approval_contract: { title, reason, required_role, status: "awaiting_approval" } }` |
| 9 | `end` | Marks workflow completion and records final summary. | `summary: string` | `{ final_status: "completed", summary }` |

## Supported Trigger Types
1. `manual`
2. `scheduled`
3. `customer_created`
4. `property_created`
5. `ticket_created`
6. `ticket_status_changed`
7. `document_uploaded`
8. `agent_task_completed`
9. `business_rule_matched`
