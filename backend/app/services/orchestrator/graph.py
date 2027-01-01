"""
Phase 5 Multi-Agent Supervisor Graph.
Coordinates specialized enterprise agents, executes tenant-scoped tools,
enforces prompt-injection safety & HITL approval gates, and emits full node traces.
"""
import re
import time
from typing import List
from sqlalchemy.orm import Session

from ..rag.qa_engine import detect_prompt_injection
from .state import OrchestratorState
from .tools import (
    tool_check_integration_health,
    tool_create_approval_gate,
    tool_evaluate_workflow_gates,
    tool_list_open_tickets,
    tool_query_portfolio_kpis,
    tool_search_knowledge_base,
)


def _plan_agents(goal: str) -> List[str]:
    g = goal.lower()
    chosen: List[str] = []
    if any(k in g for k in ["ticket", "maintenance", "hvac", "plumbing", "repair", "sla", "support", "tenant"]):
        chosen.append("customer-support-agent")
    if any(k in g for k in ["policy", "lease", "sla", "document", "clause", "manual", "compliance", "knowledge", "rag"]):
        chosen.append("knowledge-retrieval-agent")
    if any(k in g for k in ["workflow", "approve", "approval", "spend", "threshold", "route", "escalate", "gate"]):
        chosen.append("workflow-automation-agent")
    if any(k in g for k in ["sync", "crm", "erp", "salesforce", "sap", "whatsapp", "email", "integration", "connector"]):
        chosen.append("integration-agent")
    if any(k in g for k in ["report", "kpi", "revenue", "occupancy", "portfolio", "brief", "executive", "analytics"]):
        chosen.append("reporting-agent")

    if not chosen:
        chosen = ["knowledge-retrieval-agent", "reporting-agent"]
    return chosen


def _extract_dollar_amount(text: str) -> float:
    m = re.search(r"\$\s*([\d,]+(?:\.\d{1,2})?)", text)
    if not m:
        return 0.0
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return 0.0


def run_multi_agent_orchestration(
    db: Session,
    organization_id: int,
    actor_name: str,
    actor_role: str,
    goal: str,
    forced_agents: List[str] | None = None,
) -> OrchestratorState:
    start = time.perf_counter()
    state = OrchestratorState(
        organization_id=organization_id,
        actor_name=actor_name,
        actor_role=actor_role,
        goal=goal.strip(),
    )

    # Node 1: Security & Prompt-Injection Guard
    if detect_prompt_injection(state.goal):
        state.status = "blocked"
        state.steps_trace.append(
            {"node": "security_guardrail", "status": "blocked", "detail": "Blocked prompt-injection attempt in orchestration goal"}
        )
        state.final_output = (
            "Orchestration halted by enterprise security guardrail: goal contained disallowed instruction-override directives."
        )
        state.latency_ms = max(1, int((time.perf_counter() - start) * 1000))
        return state

    state.steps_trace.append(
        {"node": "security_guardrail", "status": "completed", "detail": "Goal cleared prompt-injection and tenant-scope checks"}
    )

    # Node 2: Supervisor Planning
    state.selected_agents = forced_agents if forced_agents else _plan_agents(state.goal)
    state.steps_trace.append(
        {
            "node": "supervisor_planner",
            "status": "completed",
            "detail": f"Decomposed directive across {len(state.selected_agents)} specialist agent(s): {', '.join(state.selected_agents)}",
        }
    )

    findings: List[str] = []

    # Node 3: Specialist Agent Tool Execution
    for slug in state.selected_agents:
        if slug == "customer-support-agent":
            res = tool_list_open_tickets(db, organization_id)
            state.tool_calls.append({"agent": slug, "tool": "list_open_tickets", "result": res})
            state.steps_trace.append(
                {
                    "node": "agent:customer_support",
                    "status": "completed",
                    "detail": f"Triaged {res['open_count']} open tickets ({res['high_or_critical_count']} high/critical, est. ${res['total_estimated_cost']:,.0f})",
                }
            )
            findings.append(
                f"Customer Support Agent triaged {res['open_count']} active tickets ({res['high_or_critical_count']} high/critical priority, total est. ${res['total_estimated_cost']:,.0f})."
            )

        elif slug == "knowledge-retrieval-agent":
            res = tool_search_knowledge_base(db, organization_id, state.goal, top_k=3)
            state.tool_calls.append({"agent": slug, "tool": "search_knowledge_base", "result": res})
            state.citations.extend(res["citations"])
            state.steps_trace.append(
                {
                    "node": "agent:knowledge_retrieval",
                    "status": "completed",
                    "detail": f"Retrieved {res['matched_count']} verified document passage(s) via hybrid RAG",
                }
            )
            if res["citations"]:
                titles = ", ".join(sorted({c["title"] for c in res["citations"]}))
                findings.append(
                    f"Knowledge Retrieval Agent grounded guidance in {res['matched_count']} passage(s) from [{titles}]."
                )
            else:
                findings.append("Knowledge Retrieval Agent found no matching policy documents for this query.")

        elif slug == "workflow-automation-agent":
            gate = tool_evaluate_workflow_gates(db, organization_id)
            state.tool_calls.append({"agent": slug, "tool": "evaluate_workflow_gates", "result": gate})
            requested_amt = _extract_dollar_amount(state.goal)
            wants_approval = any(k in state.goal.lower() for k in ["approve", "approval", "route", "escalate"]) or (
                requested_amt > gate["auto_approve_threshold_usd"]
            )
            if wants_approval:
                appr = tool_create_approval_gate(
                    db=db,
                    organization_id=organization_id,
                    actor_name=actor_name,
                    title=f"Agent Orchestration Approval: {state.goal[:110]}",
                    description=f"Routed by Workflow Automation Agent. Org threshold: ${gate['auto_approve_threshold_usd']:,.0f}.",
                    amount=requested_amt,
                    category="Workflow Action",
                )
                state.requires_approval = True
                state.approval_id = appr["approval_id"]
                state.status = "awaiting_approval"
                state.tool_calls.append({"agent": slug, "tool": "create_approval_gate", "result": appr})
                state.steps_trace.append(
                    {
                        "node": "hitl_approval_gate",
                        "status": "awaiting_approval",
                        "detail": f"Created Approval Request #{appr['approval_id']} in Approval Centre",
                    }
                )
                findings.append(
                    f"Workflow Automation Agent created HITL Approval Request #{appr['approval_id']} (org auto-approve limit: ${gate['auto_approve_threshold_usd']:,.0f})."
                )
            else:
                state.steps_trace.append(
                    {
                        "node": "agent:workflow_automation",
                        "status": "completed",
                        "detail": f"Checked {gate['active_workflows']} active workflows ({gate['pending_approvals']} pending approvals)",
                    }
                )
                findings.append(
                    f"Workflow Automation Agent verified {gate['active_workflows']} active workflows ({gate['pending_approvals']} pending approvals)."
                )

        elif slug == "integration-agent":
            res = tool_check_integration_health(db, organization_id)
            state.tool_calls.append({"agent": slug, "tool": "check_integration_health", "result": res})
            state.steps_trace.append(
                {
                    "node": "agent:integration",
                    "status": "completed",
                    "detail": f"Probed {res['total_connectors']} connectors ({res['connected_count']} connected)",
                }
            )
            findings.append(
                f"Integration Agent confirmed {res['connected_count']}/{res['total_connectors']} enterprise connectors healthy."
            )

        elif slug == "reporting-agent":
            res = tool_query_portfolio_kpis(db, organization_id)
            state.tool_calls.append({"agent": slug, "tool": "query_portfolio_kpis", "result": res})
            state.steps_trace.append(
                {
                    "node": "agent:reporting",
                    "status": "completed",
                    "detail": f"Aggregated KPIs: {res['total_properties']} properties, {res['avg_occupancy_pct']}% occupancy",
                }
            )
            findings.append(
                f"Reporting Agent summarized portfolio: {res['total_properties']} properties across {res['total_customers']} accounts, {res['avg_occupancy_pct']}% occupancy, and ${res['monthly_revenue_usd']:,.0f}/mo recurring revenue."
            )

    # Node 4: Executive Synthesis
    state.steps_trace.append(
        {"node": "executive_synthesizer", "status": "completed", "detail": f"Synthesized {len(findings)} agent finding(s)"}
    )
    state.final_output = " ".join(findings)
    state.latency_ms = max(1, int((time.perf_counter() - start) * 1000))
    return state
