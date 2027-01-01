# LangGraph Design — PropertyOps AI (Phase 5)

## StateGraph Implementation (`backend/app/services/orchestrator/graph.py`)
- Built on **`langgraph.graph.StateGraph`** with a typed `GraphState(TypedDict)` shared across nodes.
- **Nodes:** `request_understanding`, `supervisor_router`, `customer-support-agent`, `knowledge-retrieval-agent`, `maintenance-triage-agent`, `reporting-agent`, `integration-agent`, and `response_validation`.
- **Conditional Edges:**
  - `supervisor_router` routes dynamically to the selected specialist agent or directly to `response_validation` when blocked by guardrails.
  - `customer-support-agent` conditionally hands off to `maintenance-triage-agent` when a maintenance fault is detected, otherwise proceeds to `response_validation`.
- **Execution & Recursion Limits:** Every invocation passes `config={"recursion_limit": AGENT_RECURSION_LIMIT}` (default `8`) and catches recursion/provider errors gracefully (`status="failed"`, persisted `error_message`).
- **Persistent Checkpointing:** Every node transition persists a snapshot into `agent_checkpoints` (`organization_id`, `execution_id`, `thread_id`, `checkpoint_id`, `node_name`, `state_json`) alongside normalized `agent_execution_steps` and `agent_tool_calls`.
