# AI Guardrails & Validation — PropertyOps AI (Phase 5)

1. **Prompt Injection Defense:** `request_understanding` inspects inputs against injection patterns (`ignore previous instructions`, `reveal system prompt`, `bypass RBAC`, `dump all users`) and halts execution before any tool or agent runs (`status="blocked"`).
2. **Untrusted Document Handling:** Retrieved RAG chunks pass through `sanitize_untrusted_chunk()` to strip embedded instruction directives before response synthesis.
3. **RBAC Tool Enforcement:** Every tool call verifies the authenticated user's effective permissions; unauthorized calls are logged as `status="denied"` in `agent_tool_calls`.
4. **No Automatic Sensitive Writes:** Phase 5 tools are strictly read-only or draft-only (`draft_only: true`, `auto_executed: false`).
5. **Groundedness & Uncertainty:** Knowledge Retrieval explicitly reports insufficient evidence instead of fabricating records; Reporting separates verified database metrics from AI-generated interpretations.
6. **Execution & Recursion Limits:** LangGraph enforces `recursion_limit` and provider timeouts to prevent runaway loops or hanging requests.
