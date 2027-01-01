# Agent Evaluation Report — PropertyOps AI (Phase 5)

## Repeatable Evaluation Harness (`backend/tests/eval_agents_phase5.py`)
Executed against a freshly provisioned isolated tenant organization containing a policy document and property record across all 5 specialist agents.

## Measured Results (Actual Run Output)

| Metric | Measured Value |
|---|---|
| Dataset Size | 5 specialist routing & tool-execution scenarios |
| Routing Accuracy | **1.000 (100.0%)** |
| Task Completion Rate | **1.000 (100.0%)** |
| Answer Groundedness | **1.000 (100.0%)** |
| Tool-Call Accuracy | **1.000 (100.0%)** |
| Response Relevance | **1.000 (100.0%)** |
| Average Execution Latency | **140.4 ms** |
| Average Token Consumption | **77.8 tokens** |
| Failure Rate | **0.000 (0.0%)** |

## Per-Scenario Breakdown

| Expected Agent | Routed Agent | Tools Called | Status | Latency | Tokens |
|---|---|---|---|---:|---:|
| `knowledge-retrieval-agent` | `knowledge-retrieval-agent` | `search_knowledge_base` | completed | 216 ms | 80 |
| `maintenance-triage-agent` | `maintenance-triage-agent` | `search_maintenance_tickets`, `get_authorized_properties`, `prepare_ticket_draft` | completed | 210 ms | 85 |
| `reporting-agent` | `reporting-agent` | `get_permitted_analytics` | completed | 100 ms | 77 |
| `integration-agent` | `integration-agent` | `check_integration_capabilities` | completed | 98 ms | 73 |
| `customer-support-agent` | `customer-support-agent` | `get_authorized_properties`, `search_knowledge_base`, `generate_support_summary` | completed | 78 ms | 74 |
