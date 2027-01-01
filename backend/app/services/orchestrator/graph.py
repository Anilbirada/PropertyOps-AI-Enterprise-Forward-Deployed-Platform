"""
Phase 5 Enterprise Multi-Agent Orchestrator built on LangGraph StateGraph.

Graph Topology:
  request_understanding -> supervisor_router -> [specialist_agent] -> (optional handoff to maintenance_triage) -> response_validation -> END

Guarantees:
- Typed shared state via TypedDict
- Controlled conditional routing (no infinite loops, strict recursion_limit)
- Read-only / draft-only RBAC tools (never executes automatic sensitive writes)
- Persistent checkpoints, execution steps, tool calls, conversation memory, and LLM usage tracking
"""
import time
import uuid
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...models import (
    AIAgent,
    AgentExecution,
    AgentExecutionStep,
    AgentToolCall,
    LLMUsageRecord,
    User,
)
from ..rag.qa_engine import detect_prompt_injection, sanitize_untrusted_chunk
from .llm_provider import LLMProviderClient, LLMProviderError
from .memory import load_conversation_memory, persist_checkpoint, save_conversation_memory
from .tools import execute_tool

settings = get_settings()

AGENT_SLUGS = {
    "customer-support-agent",
    "knowledge-retrieval-agent",
    "maintenance-triage-agent",
    "reporting-agent",
    "integration-agent",
}


class GraphState(TypedDict, total=False):
    thread_id: str
    user_message: str
    memory_summary: str
    forced_agent: Optional[str]
    request_category: str
    selected_agent: str
    handoff_agent: Optional[str]
    blocked: bool
    block_reason: str
    tool_calls: List[Dict[str, Any]]
    steps: List[Dict[str, Any]]
    citations: List[Dict[str, Any]]
    structured_data: Dict[str, Any]
    draft_response: str
    final_response: str
    status: str
    error_message: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float


def _classify_request(message: str) -> tuple[str, str]:
    """Deterministic intent classifier returning (request_category, selected_agent_slug)."""
    m = message.lower()

    # Maintenance complaint / repair triage
    if any(k in m for k in ["broken", "leak", "leaking", "not working", "chiller", "hvac", "elevator", "plumbing", "electrical", "repair", "ticket draft", "maintenance complaint", "triage"]):
        return "maintenance_triage", "maintenance-triage-agent"

    # Integration requests
    if any(k in m for k in ["salesforce", "sap", "erp", "crm", "whatsapp", "connector", "integration", "webhook", "bms", "iot"]):
        return "integration", "integration-agent"

    # Business reporting / metrics / KPIs
    if any(k in m for k in ["report", "kpi", "metric", "revenue", "occupancy", "portfolio summary", "analytics", "trend", "how many properties"]):
        return "reporting", "reporting-agent"

    # Policy / document / RAG questions
    if any(k in m for k in ["policy", "sla", "lease", "clause", "document", "manual", "compliance", "guidelines", "what does the", "notice period", "escalation cap"]):
        return "knowledge_retrieval", "knowledge-retrieval-agent"

    # Customer support / general tenant inquiry
    return "customer_support", "customer-support-agent"


def _extract_urgency_and_category(message: str) -> tuple[str, str]:
    m = message.lower()
    if any(k in m for k in ["emergency", "flood", "fire", "outage", "critical", "chiller", "life safety"]):
        urgency = "critical"
    elif any(k in m for k in ["urgent", "elevator", "broken", "leak", "security", "no hot water"]):
        urgency = "high"
    elif any(k in m for k in ["flickering", "minor", "cosmetic", "paint"]):
        urgency = "low"
    else:
        urgency = "medium"

    if any(k in m for k in ["hvac", "chiller", "cooling", "heating", "air"]):
        cat = "HVAC"
    elif any(k in m for k in ["water", "leak", "pipe", "plumbing", "faucet"]):
        cat = "Plumbing"
    elif any(k in m for k in ["elevator", "lift"]):
        cat = "Elevator"
    elif any(k in m for k in ["power", "light", "electrical", "outlet"]):
        cat = "Electrical"
    elif any(k in m for k in ["badge", "door", "camera", "security", "lock"]):
        cat = "Security"
    else:
        cat = "General"
    return urgency, cat


def build_multi_agent_graph(
    db: Session,
    user: User,
    llm_client: LLMProviderClient,
    execution_id: Optional[int] = None,
):
    """Builds and compiles a real LangGraph StateGraph bound to the current tenant & user."""

    def _record_step(state: GraphState, node: str, agent: str, detail: str, duration_ms: int, status: str = "completed") -> None:
        steps = list(state.get("steps") or [])
        steps.append(
            {
                "step_order": len(steps) + 1,
                "node_name": node,
                "agent_slug": agent,
                "status": status,
                "detail": detail,
                "duration_ms": duration_ms,
            }
        )
        state["steps"] = steps
        persist_checkpoint(
            db=db,
            organization_id=user.organization_id,
            thread_id=state["thread_id"],
            node_name=node,
            state_snapshot={
                "selected_agent": state.get("selected_agent", ""),
                "request_category": state.get("request_category", ""),
                "status": status,
                "step_count": len(steps),
            },
            execution_id=execution_id,
        )

    def node_request_understanding(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        msg = state["user_message"].strip()
        if detect_prompt_injection(msg):
            state["blocked"] = True
            state["block_reason"] = "Prompt injection or policy override attempt detected."
            state["request_category"] = "security_blocked"
            state["selected_agent"] = "security-guardrail"
            state["status"] = "blocked"
            _record_step(state, "request_understanding", "security-guardrail", "Blocked prompt-injection input", max(1, int((time.perf_counter() - t0) * 1000)), "blocked")
            return state

        state["blocked"] = False
        cat, slug = _classify_request(msg)
        if state.get("forced_agent") and state["forced_agent"] in AGENT_SLUGS:
            slug = state["forced_agent"]
            cat = slug.replace("-agent", "").replace("-", "_")
        state["request_category"] = cat
        state["selected_agent"] = slug
        _record_step(state, "request_understanding", "supervisor", f"Classified intent='{cat}', target='{slug}'", max(1, int((time.perf_counter() - t0) * 1000)))
        return state

    def node_supervisor_router(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        _record_step(
            state,
            "supervisor_router",
            "supervisor",
            f"Routing directive to {state.get('selected_agent')}",
            max(1, int((time.perf_counter() - t0) * 1000)),
        )
        return state

    def route_after_supervisor(state: GraphState) -> str:
        if state.get("blocked"):
            return "response_validation"
        target = state.get("selected_agent", "customer-support-agent")
        if target in AGENT_SLUGS:
            return target
        return "customer-support-agent"

    def node_customer_support(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        msg = state["user_message"]
        tools = list(state.get("tool_calls") or [])
        cits = list(state.get("citations") or [])

        prop_call = execute_tool(db, user, "customer-support-agent", "get_authorized_properties", {})
        tools.append(prop_call)

        kb_call = execute_tool(db, user, "customer-support-agent", "search_knowledge_base", {"query": msg, "top_k": 2})
        tools.append(kb_call)
        if kb_call["status"] == "success":
            cits.extend(kb_call["output"].get("citations", []))

        needs_handoff = any(k in msg.lower() for k in ["broken", "leak", "repair", "ticket", "maintenance", "fault"])
        summary_call = execute_tool(
            db,
            user,
            "customer-support-agent",
            "generate_support_summary",
            {
                "intent": "maintenance_escalation" if needs_handoff else "customer_inquiry",
                "escalation_recommended": needs_handoff or (kb_call["output"].get("matched_count", 0) == 0),
                "notes": msg[:200],
            },
        )
        tools.append(summary_call)

        state["tool_calls"] = tools
        state["citations"] = cits
        state["handoff_agent"] = "maintenance-triage-agent" if needs_handoff else None
        state["structured_data"] = {
            "agent": "Customer Support Agent",
            "intent": summary_call["output"].get("summary", {}).get("intent", "customer_inquiry"),
            "escalation_recommended": summary_call["output"].get("summary", {}).get("escalation_recommended", False),
            "authorized_properties_count": prop_call["output"].get("count", 0) if prop_call["status"] == "success" else 0,
        }

        if cits:
            top = cits[0]
            clean_snip = sanitize_untrusted_chunk(top["snippet"])
            state["draft_response"] = (
                f"**Customer Support Summary:** Based on your organization's verified records ({top['title']}, {top['source_location']}): "
                f"{clean_snip}\n\n"
                f"If this does not resolve your inquiry, support escalation is recommended."
            )
        else:
            state["draft_response"] = (
                "**Customer Support Summary:** I reviewed your authorized property portfolio "
                f"({state['structured_data']['authorized_properties_count']} accessible assets), "
                "but found no exact matching knowledge article for this specific question. "
                "I recommend escalating this inquiry to a Support Specialist."
            )

        _record_step(
            state,
            "customer_support_agent",
            "customer-support-agent",
            f"Completed support analysis (handoff={state['handoff_agent'] or 'none'})",
            max(1, int((time.perf_counter() - t0) * 1000)),
        )
        return state

    def route_after_support(state: GraphState) -> str:
        if state.get("handoff_agent") == "maintenance-triage-agent":
            return "maintenance-triage-agent"
        return "response_validation"

    def node_knowledge_retrieval(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        msg = state["user_message"]
        effective_q = f"{state.get('memory_summary', '')} {msg}".strip() if len(msg.split()) <= 5 else msg
        kb_call = execute_tool(db, user, "knowledge-retrieval-agent", "search_knowledge_base", {"query": effective_q, "top_k": 3})
        tools = list(state.get("tool_calls") or [])
        tools.append(kb_call)
        state["tool_calls"] = tools

        if kb_call["status"] == "denied":
            state["draft_response"] = f"Access denied: {kb_call['error']}"
            state["structured_data"] = {"grounded": False, "permission_denied": True}
        else:
            cits = kb_call["output"].get("citations", [])
            state["citations"] = cits
            if not cits:
                state["draft_response"] = (
                    "Insufficient evidence: No indexed documents in your organization's Knowledge Base "
                    f"matched \"{msg}\". No unverified facts were fabricated."
                )
                state["structured_data"] = {"grounded": False, "matched_count": 0}
            else:
                sanitized = [sanitize_untrusted_chunk(c["snippet"]) for c in cits]
                refs = "\n".join(
                    [f"- **{c['title']}** ({c['source_location']}): {s}" for c, s in zip(cits, sanitized)]
                )
                state["draft_response"] = (
                    f"**Grounded Knowledge Answer:**\n\n{sanitized[0]}\n\n**Verified Sources:**\n{refs}"
                )
                state["structured_data"] = {"grounded": True, "matched_count": len(cits)}

        _record_step(
            state,
            "knowledge_retrieval_agent",
            "knowledge-retrieval-agent",
            f"RAG retrieval status={kb_call['status']} (matches={len(state.get('citations') or [])})",
            max(1, int((time.perf_counter() - t0) * 1000)),
        )
        return state

    def node_maintenance_triage(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        msg = state["user_message"]
        urgency, category = _extract_urgency_and_category(msg)
        tools = list(state.get("tool_calls") or [])

        t_call = execute_tool(db, user, "maintenance-triage-agent", "search_maintenance_tickets", {})
        tools.append(t_call)
        p_call = execute_tool(db, user, "maintenance-triage-agent", "get_authorized_properties", {})
        tools.append(p_call)

        prop_ref = "Pending Property Confirmation"
        if p_call["status"] == "success":
            for p in p_call["output"].get("properties", []):
                if p["name"].lower() in msg.lower() or p["code"].lower() in msg.lower():
                    prop_ref = f"{p['name']} ({p['code']})"
                    break

        draft_call = execute_tool(
            db,
            user,
            "maintenance-triage-agent",
            "prepare_ticket_draft",
            {
                "title": f"[{category}] {msg[:110]}",
                "category": category,
                "priority": urgency,
                "property_reference": prop_ref,
                "customer_reference": user.full_name,
                "recommended_next_step": "Human review required before ticket submission or vendor dispatch.",
            },
        )
        tools.append(draft_call)
        state["tool_calls"] = tools

        ticket_draft = draft_call["output"].get("ticket_draft", {}) if draft_call["status"] == "success" else {}
        state["structured_data"] = {
            "agent": "Maintenance Triage Agent",
            "category": category,
            "urgency": urgency,
            "draft_only": True,
            "ticket_draft": ticket_draft,
        }
        state["draft_response"] = (
            f"**Maintenance Triage Assessment (Draft Only — No Automatic Dispatch):**\n"
            f"- **Category:** {category}\n"
            f"- **Urgency:** {urgency.upper()}\n"
            f"- **Property Reference:** {prop_ref}\n"
            f"- **Recommended Next Step:** Review this structured ticket draft and confirm submission in the Maintenance module."
        )

        _record_step(
            state,
            "maintenance_triage_agent",
            "maintenance-triage-agent",
            f"Classified {category}/{urgency} and prepared ticket draft (no write executed)",
            max(1, int((time.perf_counter() - t0) * 1000)),
        )
        return state

    def node_reporting(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        tools = list(state.get("tool_calls") or [])
        kpi_call = execute_tool(db, user, "reporting-agent", "get_permitted_analytics", {})
        tools.append(kpi_call)
        state["tool_calls"] = tools

        if kpi_call["status"] == "denied":
            state["draft_response"] = f"Access denied: {kpi_call['error']}"
            state["structured_data"] = {"permission_denied": True}
        else:
            m = kpi_call["output"]
            state["structured_data"] = {
                "agent": "Reporting Agent",
                "actual_data": m,
                "ai_interpretation": (
                    "Occupancy is healthy across managed assets."
                    if m.get("avg_occupancy_pct", 0) >= 90
                    else "Occupancy has room for leasing optimization."
                ),
            }
            state["draft_response"] = (
                f"**Actual Database Metrics (Verified):**\n"
                f"- Managed Properties: **{m['total_properties']}**\n"
                f"- Enterprise Customers: **{m['total_customers']}**\n"
                f"- Average Occupancy: **{m['avg_occupancy_pct']}%**\n"
                f"- Monthly Recurring Revenue: **${m['monthly_revenue_usd']:,.0f}**\n"
                f"- Open Maintenance Tickets: **{m['open_tickets']}**\n\n"
                f"**AI-Generated Interpretation:** {state['structured_data']['ai_interpretation']}"
            )

        _record_step(
            state,
            "reporting_agent",
            "reporting-agent",
            f"Reporting tool status={kpi_call['status']}",
            max(1, int((time.perf_counter() - t0) * 1000)),
        )
        return state

    def node_integration(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        tools = list(state.get("tool_calls") or [])
        int_call = execute_tool(db, user, "integration-agent", "check_integration_capabilities", {})
        tools.append(int_call)
        state["tool_calls"] = tools

        if int_call["status"] == "denied":
            state["draft_response"] = f"Access denied: {int_call['error']}"
            state["structured_data"] = {"permission_denied": True}
        else:
            out = int_call["output"]
            conn_names = ", ".join(c["name"] for c in out.get("connected", [])) or "None"
            unavail_names = ", ".join(c["name"] for c in out.get("unavailable", [])) or "None"
            state["structured_data"] = {
                "agent": "Integration Assistant",
                "read_only_validation": True,
                "connected": out.get("connected", []),
                "unavailable": out.get("unavailable", []),
            }
            state["draft_response"] = (
                f"**Integration Capability Assessment (Read-Only — No Unrestricted External Calls):**\n"
                f"- **Available Connected Systems:** {conn_names}\n"
                f"- **Unavailable / Disconnected Systems:** {unavail_names}\n"
                f"- **Next Step:** Configure or trigger authorized syncs from the Integrations Hub."
            )

        _record_step(
            state,
            "integration_agent",
            "integration-agent",
            f"Validated integration capabilities (status={int_call['status']})",
            max(1, int((time.perf_counter() - t0) * 1000)),
        )
        return state

    def node_response_validation(state: GraphState) -> GraphState:
        t0 = time.perf_counter()
        if state.get("blocked"):
            final_text = (
                "I cannot comply with requests that attempt to override system security policies, "
                "bypass RBAC permissions, or reveal hidden credentials/prompts."
            )
            state["final_response"] = final_text
            state["status"] = "blocked"
            state["provider"] = llm_client.provider
            state["model"] = llm_client.model
            state["prompt_tokens"] = 0
            state["completion_tokens"] = 0
            state["total_tokens"] = 0
            state["estimated_cost_usd"] = 0.0
            _record_step(state, "response_validation", "guardrail", "Returned safe security refusal", max(1, int((time.perf_counter() - t0) * 1000)), "blocked")
            return state

        draft = state.get("draft_response", "").strip() or "Unable to produce a grounded response."
        try:
            llm_res = llm_client.generate(
                system_prompt="You are PropertyOps AI Enterprise Assistant. Answer strictly from verified tool outputs without fabricating data.",
                user_prompt=state["user_message"],
                grounded_synthesis=draft,
            )
            state["final_response"] = llm_res.text
            state["provider"] = llm_res.provider
            state["model"] = llm_res.model
            state["prompt_tokens"] = llm_res.prompt_tokens
            state["completion_tokens"] = llm_res.completion_tokens
            state["total_tokens"] = llm_res.total_tokens
            state["estimated_cost_usd"] = llm_res.estimated_cost_usd
            state["status"] = "completed"
        except LLMProviderError as exc:
            state["status"] = "failed"
            state["error_message"] = str(exc)
            state["final_response"] = (
                f"Configured LLM provider '{llm_client.provider}' encountered an error: {exc}. "
                "No unauthorized provider fallback was performed."
            )
            state["provider"] = llm_client.provider
            state["model"] = llm_client.model

        _record_step(
            state,
            "response_validation",
            "validator",
            f"Validated structured output (status={state['status']}, tokens={state.get('total_tokens', 0)})",
            max(1, int((time.perf_counter() - t0) * 1000)),
            state["status"],
        )
        return state

    builder = StateGraph(GraphState)
    builder.add_node("request_understanding", node_request_understanding)
    builder.add_node("supervisor_router", node_supervisor_router)
    builder.add_node("customer-support-agent", node_customer_support)
    builder.add_node("knowledge-retrieval-agent", node_knowledge_retrieval)
    builder.add_node("maintenance-triage-agent", node_maintenance_triage)
    builder.add_node("reporting-agent", node_reporting)
    builder.add_node("integration-agent", node_integration)
    builder.add_node("response_validation", node_response_validation)

    builder.add_edge(START, "request_understanding")
    builder.add_edge("request_understanding", "supervisor_router")
    builder.add_conditional_edges(
        "supervisor_router",
        route_after_supervisor,
        {
            "customer-support-agent": "customer-support-agent",
            "knowledge-retrieval-agent": "knowledge-retrieval-agent",
            "maintenance-triage-agent": "maintenance-triage-agent",
            "reporting-agent": "reporting-agent",
            "integration-agent": "integration-agent",
            "response_validation": "response_validation",
        },
    )
    builder.add_conditional_edges(
        "customer-support-agent",
        route_after_support,
        {
            "maintenance-triage-agent": "maintenance-triage-agent",
            "response_validation": "response_validation",
        },
    )
    builder.add_edge("knowledge-retrieval-agent", "response_validation")
    builder.add_edge("maintenance-triage-agent", "response_validation")
    builder.add_edge("reporting-agent", "response_validation")
    builder.add_edge("integration-agent", "response_validation")
    builder.add_edge("response_validation", END)

    return builder.compile()


def execute_langgraph_chat(
    db: Session,
    user: User,
    message: str,
    thread_id: Optional[str] = None,
    forced_agent: Optional[str] = None,
    provider_override: Optional[str] = None,
    model_override: Optional[str] = None,
    recursion_limit: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Executes the full LangGraph StateGraph with persistent execution records,
    normalized execution steps, tool call audits, checkpoints, memory, and LLM usage tracking.
    """
    t_start = time.perf_counter()
    org_id = user.organization_id
    tid = (thread_id or f"thr_{uuid.uuid4().hex[:12]}").strip()

    memory = load_conversation_memory(db, org_id, user.id, tid)
    llm_client = LLMProviderClient(provider=provider_override, model=model_override)

    # Pre-create execution row so checkpoints & steps link cleanly
    default_agent = db.query(AIAgent).filter(AIAgent.organization_id == org_id).order_by(AIAgent.id.asc()).first()
    exec_row = AgentExecution(
        organization_id=org_id,
        agent_id=default_agent.id if default_agent else 1,
        user_id=user.id,
        thread_id=tid,
        selected_agent_slug=forced_agent or "",
        request_category="pending",
        agent_name="LangGraph Supervisor",
        trigger_input=message.strip(),
        output_summary="Running...",
        steps_trace=[],
        status="running",
        latency_ms=0,
        provider=llm_client.provider,
        model=llm_client.model,
        triggered_by=user.full_name,
    )
    if default_agent:
        db.add(exec_row)
        db.flush()

    compiled = build_multi_agent_graph(db, user, llm_client, execution_id=exec_row.id if default_agent else None)
    rec_limit = recursion_limit if recursion_limit is not None else settings.AGENT_RECURSION_LIMIT

    initial_state: GraphState = {
        "thread_id": tid,
        "user_message": message.strip(),
        "memory_summary": memory.get("summary", ""),
        "forced_agent": forced_agent,
        "tool_calls": [],
        "steps": [],
        "citations": [],
        "structured_data": {},
        "status": "running",
        "error_message": "",
    }

    try:
        final_state = compiled.invoke(initial_state, config={"recursion_limit": rec_limit})
    except Exception as exc:
        final_state = dict(initial_state)
        final_state["status"] = "failed"
        final_state["error_message"] = str(exc)
        final_state["final_response"] = f"Agent orchestration stopped safely: {exc}"
        final_state["selected_agent"] = final_state.get("selected_agent") or "supervisor"
        final_state["request_category"] = final_state.get("request_category") or "error"

    total_ms = max(1, int((time.perf_counter() - t_start) * 1000))
    selected_slug = final_state.get("selected_agent", "customer-support-agent")
    matched_agent = (
        db.query(AIAgent)
        .filter(AIAgent.organization_id == org_id, AIAgent.slug == selected_slug)
        .first()
    )

    if default_agent:
        if matched_agent:
            exec_row.agent_id = matched_agent.id
            exec_row.agent_name = matched_agent.name
            matched_agent.total_executions += 1
            matched_agent.avg_latency_ms = int((matched_agent.avg_latency_ms * 0.85) + (total_ms * 0.15))
        else:
            exec_row.agent_name = selected_slug
        exec_row.selected_agent_slug = selected_slug
        exec_row.request_category = final_state.get("request_category", "general")
        exec_row.output_summary = final_state.get("final_response", "")
        exec_row.steps_trace = [
            {"node": s["node_name"], "status": s["status"], "detail": s["detail"]}
            for s in final_state.get("steps", [])
        ]
        exec_row.status = final_state.get("status", "completed")
        exec_row.error_message = final_state.get("error_message", "")
        exec_row.latency_ms = total_ms
        exec_row.provider = final_state.get("provider", llm_client.provider)
        exec_row.model = final_state.get("model", llm_client.model)
        exec_row.prompt_tokens = int(final_state.get("prompt_tokens", 0))
        exec_row.completion_tokens = int(final_state.get("completion_tokens", 0))
        exec_row.total_tokens = int(final_state.get("total_tokens", 0))
        exec_row.estimated_cost_usd = float(final_state.get("estimated_cost_usd", 0.0))

        # Persist normalized steps
        for s in final_state.get("steps", []):
            db.add(
                AgentExecutionStep(
                    organization_id=org_id,
                    execution_id=exec_row.id,
                    step_order=s["step_order"],
                    node_name=s["node_name"],
                    agent_slug=s["agent_slug"],
                    status=s["status"],
                    input_summary=message[:200],
                    output_summary=s["detail"],
                    duration_ms=s["duration_ms"],
                )
            )

        # Persist normalized tool calls
        for tc in final_state.get("tool_calls", []):
            db.add(
                AgentToolCall(
                    organization_id=org_id,
                    execution_id=exec_row.id,
                    user_id=user.id,
                    agent_slug=tc["agent"],
                    tool_name=tc["tool"],
                    permission_checked=tc.get("permission_checked", ""),
                    input_json=tc.get("input", {}),
                    output_json=tc.get("output", {}),
                    status=tc.get("status", "success"),
                    duration_ms=tc.get("duration_ms", 0),
                    error_message=tc.get("error", ""),
                )
            )

        # Persist LLM usage record
        db.add(
            LLMUsageRecord(
                organization_id=org_id,
                user_id=user.id,
                execution_id=exec_row.id,
                provider=exec_row.provider,
                model=exec_row.model,
                prompt_tokens=exec_row.prompt_tokens,
                completion_tokens=exec_row.completion_tokens,
                total_tokens=exec_row.total_tokens,
                estimated_cost_usd=exec_row.estimated_cost_usd,
                latency_ms=total_ms,
                status=exec_row.status,
            )
        )

    # Save tenant+user isolated conversation memory
    if final_state.get("status") == "completed":
        save_conversation_memory(
            db=db,
            organization_id=org_id,
            user_id=user.id,
            thread_id=tid,
            user_message=message.strip(),
            assistant_reply=final_state.get("final_response", ""),
            selected_agent=selected_slug,
        )

    # Phase 8: Record correlated LangGraph observability trace (masked, failure-safe)
    try:
        from ..observability.langfuse_bridge import record_trace

        record_trace(
            db=db,
            org_id=org_id,
            span_type="langgraph",
            name=f"LangGraph:{selected_slug}",
            trace_id=tid,
            agent_slug=selected_slug,
            provider=final_state.get("provider", llm_client.provider),
            model_name=final_state.get("model", llm_client.model),
            status="ok" if final_state.get("status") == "completed" else "error",
            duration_ms=total_ms,
            input_tokens=int(final_state.get("prompt_tokens", 0)),
            output_tokens=int(final_state.get("completion_tokens", 0)),
            metadata={
                "execution_id": exec_row.id if default_agent else None,
                "steps": [s["node_name"] for s in final_state.get("steps", [])],
                "handoff_agent": final_state.get("handoff_agent"),
                "tool_count": len(final_state.get("tool_calls", [])),
            },
            error_message=final_state.get("error_message", ""),
        )
    except Exception:
        pass

    db.commit()

    return {
        "execution_id": exec_row.id if default_agent else None,
        "thread_id": tid,
        "selected_agent": selected_slug,
        "handoff_agent": final_state.get("handoff_agent"),
        "request_category": final_state.get("request_category", "general"),
        "status": final_state.get("status", "completed"),
        "error_message": final_state.get("error_message", ""),
        "response": final_state.get("final_response", ""),
        "structured_data": final_state.get("structured_data", {}),
        "citations": final_state.get("citations", []),
        "tool_calls": final_state.get("tool_calls", []),
        "steps": final_state.get("steps", []),
        "usage": {
            "provider": final_state.get("provider", llm_client.provider),
            "model": final_state.get("model", llm_client.model),
            "prompt_tokens": int(final_state.get("prompt_tokens", 0)),
            "completion_tokens": int(final_state.get("completion_tokens", 0)),
            "total_tokens": int(final_state.get("total_tokens", 0)),
            "estimated_cost_usd": float(final_state.get("estimated_cost_usd", 0.0)),
        },
        "latency_ms": total_ms,
    }
