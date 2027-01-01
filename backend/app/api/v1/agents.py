from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    AIAgent,
    AgentCheckpoint,
    AgentExecution,
    AgentExecutionStep,
    AgentToolCall,
    LLMUsageRecord,
    User,
)
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import AgentChatRequest, AgentExecuteRequest, AgentStatusUpdate, AgentTestRequest
from ...services.audit_service import record_user_audit
from ...services.orchestrator.graph import execute_langgraph_chat
from ...services.orchestrator.llm_provider import check_provider_availability
from ...services.orchestrator.tools import REGISTERED_TOOLS

router = APIRouter(prefix="/agents", tags=["Multi-Agent LangGraph Orchestration"])


def _serialize_agent(a: AIAgent) -> dict:
    return {
        "id": a.id,
        "slug": a.slug,
        "name": a.name,
        "agent_type": a.agent_type,
        "description": a.description,
        "status": a.status,
        "provider": a.provider,
        "model": a.model,
        "temperature": a.temperature,
        "max_tokens": a.max_tokens,
        "timeout_seconds": a.timeout_seconds,
        "responsibilities": a.responsibilities or [],
        "required_permissions": a.required_permissions or [],
        "total_executions": a.total_executions,
        "success_rate": a.success_rate,
        "avg_latency_ms": a.avg_latency_ms,
        "capabilities": a.capabilities or [],
        "last_run_at": a.last_run_at.isoformat() if a.last_run_at else None,
    }


def _serialize_execution(e: AgentExecution) -> dict:
    return {
        "id": e.id,
        "agent_id": e.agent_id,
        "agent_name": e.agent_name,
        "selected_agent_slug": e.selected_agent_slug,
        "request_category": e.request_category,
        "thread_id": e.thread_id,
        "trigger_input": e.trigger_input,
        "output_summary": e.output_summary,
        "steps_trace": e.steps_trace or [],
        "status": e.status,
        "error_message": e.error_message,
        "latency_ms": e.latency_ms,
        "provider": e.provider,
        "model": e.model,
        "prompt_tokens": e.prompt_tokens,
        "completion_tokens": e.completion_tokens,
        "total_tokens": e.total_tokens,
        "estimated_cost_usd": e.estimated_cost_usd,
        "triggered_by": e.triggered_by,
        "created_at": e.created_at.isoformat(),
    }


@router.get("")
def list_agents(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    org_id = current_user.organization_id
    agents = (
        db.query(AIAgent)
        .filter(AIAgent.organization_id == org_id)
        .order_by(AIAgent.id.asc())
        .all()
    )
    executions = (
        db.query(AgentExecution)
        .filter(AgentExecution.organization_id == org_id)
        .order_by(AgentExecution.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "agents": [_serialize_agent(a) for a in agents],
        "executions": [_serialize_execution(e) for e in executions],
    }


@router.get("/health")
def agents_health(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    org_id = current_user.organization_id
    agents = db.query(AIAgent).filter(AIAgent.organization_id == org_id).all()
    active = sum(1 for a in agents if a.status == "active")
    return {
        "status": "healthy" if active > 0 else "degraded",
        "langgraph_engine": "StateGraph (compiled)",
        "total_agents": len(agents),
        "active_agents": active,
        "registered_tools": len(REGISTERED_TOOLS),
        "llm_providers": check_provider_availability(),
    }


@router.get("/tools")
def list_agent_tools(
    current_user: User = Depends(require_permissions("agents.view")),
):
    return {"tools": REGISTERED_TOOLS, "count": len(REGISTERED_TOOLS)}


@router.get("/usage")
def agents_usage_and_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    org_id = current_user.organization_id
    execs = db.query(AgentExecution).filter(AgentExecution.organization_id == org_id).all()
    agents = db.query(AIAgent).filter(AIAgent.organization_id == org_id).all()

    total_execs = len(execs)
    successful = sum(1 for e in execs if e.status == "completed")
    failed = sum(1 for e in execs if e.status == "failed")
    blocked = sum(1 for e in execs if e.status == "blocked")
    total_tokens = sum(e.total_tokens for e in execs)
    total_cost = round(sum(e.estimated_cost_usd for e in execs), 6)
    avg_latency = int(sum(e.latency_ms for e in execs) / total_execs) if total_execs else 0

    by_category: dict[str, int] = {}
    by_agent: dict[str, dict] = {}
    for e in execs:
        cat = e.request_category or "general"
        by_category[cat] = by_category.get(cat, 0) + 1
        ag_key = e.selected_agent_slug or e.agent_name
        bucket = by_agent.setdefault(ag_key, {"agent": ag_key, "runs": 0, "tokens": 0, "failures": 0})
        bucket["runs"] += 1
        bucket["tokens"] += e.total_tokens
        if e.status == "failed":
            bucket["failures"] += 1

    return {
        "summary": {
            "total_agents": len(agents),
            "active_agents": sum(1 for a in agents if a.status == "active"),
            "total_executions": total_execs,
            "successful_executions": successful,
            "failed_executions": failed,
            "blocked_executions": blocked,
            "success_rate": round((successful / total_execs) * 100, 1) if total_execs else 100.0,
            "avg_latency_ms": avg_latency,
            "total_tokens": total_tokens,
            "estimated_cost_usd": total_cost,
            "registered_tools": len(REGISTERED_TOOLS),
        },
        "by_category": [{"category": k, "count": v} for k, v in by_category.items()],
        "by_agent": list(by_agent.values()),
    }


@router.get("/metrics")
def agents_metrics_alias(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    return agents_usage_and_analytics(db=db, current_user=current_user)["summary"]


@router.post("/chat")
def agents_chat(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("assistant.use")),
):
    """Primary Phase 5 LangGraph Multi-Agent Chat endpoint with routing, memory, checkpoints, and RBAC tools."""
    result = execute_langgraph_chat(
        db=db,
        user=current_user,
        message=payload.message,
        thread_id=payload.thread_id,
        forced_agent=payload.agent_slug,
        provider_override=payload.provider,
        model_override=payload.model,
    )
    record_user_audit(
        db,
        current_user,
        action="LANGGRAPH_AGENT_CHAT",
        resource=result["selected_agent"],
        details=f"status={result['status']}, category={result['request_category']}, tools={len(result['tool_calls'])}",
    )
    db.commit()
    return result


@router.get("/executions")
def list_all_executions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    agent_slug: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    q = db.query(AgentExecution).filter(AgentExecution.organization_id == current_user.organization_id)
    if status_filter and status_filter != "all":
        q = q.filter(AgentExecution.status == status_filter)
    if agent_slug and agent_slug != "all":
        q = q.filter(AgentExecution.selected_agent_slug == agent_slug)
    rows = q.order_by(AgentExecution.created_at.desc()).limit(limit).all()
    return {"items": [_serialize_execution(e) for e in rows], "count": len(rows)}


@router.get("/executions/{execution_id}")
def get_execution_detail(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    repo = TenantRepository(db, AgentExecution, current_user.organization_id)
    ex = repo.get_by_id(execution_id)
    if not ex:
        raise HTTPException(status_code=404, detail="Execution not found")

    tool_calls = (
        db.query(AgentToolCall)
        .filter(
            AgentToolCall.execution_id == ex.id,
            AgentToolCall.organization_id == current_user.organization_id,
        )
        .order_by(AgentToolCall.id.asc())
        .all()
    )
    checkpoints = (
        db.query(AgentCheckpoint)
        .filter(
            AgentCheckpoint.execution_id == ex.id,
            AgentCheckpoint.organization_id == current_user.organization_id,
        )
        .order_by(AgentCheckpoint.id.asc())
        .all()
    )
    return {
        "execution": _serialize_execution(ex),
        "tool_calls": [
            {
                "id": tc.id,
                "agent_slug": tc.agent_slug,
                "tool_name": tc.tool_name,
                "permission_checked": tc.permission_checked,
                "input_json": tc.input_json,
                "output_json": tc.output_json,
                "status": tc.status,
                "duration_ms": tc.duration_ms,
                "error_message": tc.error_message,
            }
            for tc in tool_calls
        ],
        "checkpoints": [
            {
                "checkpoint_id": ck.checkpoint_id,
                "node_name": ck.node_name,
                "state_json": ck.state_json,
                "created_at": ck.created_at.isoformat(),
            }
            for ck in checkpoints
        ],
    }


@router.get("/executions/{execution_id}/steps")
def get_execution_steps(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    repo = TenantRepository(db, AgentExecution, current_user.organization_id)
    ex = repo.get_by_id(execution_id)
    if not ex:
        raise HTTPException(status_code=404, detail="Execution not found")
    steps = (
        db.query(AgentExecutionStep)
        .filter(
            AgentExecutionStep.execution_id == ex.id,
            AgentExecutionStep.organization_id == current_user.organization_id,
        )
        .order_by(AgentExecutionStep.step_order.asc())
        .all()
    )
    return {
        "execution_id": ex.id,
        "steps": [
            {
                "id": s.id,
                "step_order": s.step_order,
                "node_name": s.node_name,
                "agent_slug": s.agent_slug,
                "status": s.status,
                "input_summary": s.input_summary,
                "output_summary": s.output_summary,
                "duration_ms": s.duration_ms,
                "error_message": s.error_message,
            }
            for s in steps
        ],
    }


@router.get("/{agent_id}")
def get_agent_by_id(
    agent_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    repo = TenantRepository(db, AIAgent, current_user.organization_id)
    agent = repo.get_by_id(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="AI Agent not found")
    return _serialize_agent(agent)


@router.get("/{agent_id}/executions")
def list_agent_executions(
    agent_id: int,
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    repo = TenantRepository(db, AIAgent, current_user.organization_id)
    agent = repo.get_by_id(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="AI Agent not found")
    rows = (
        db.query(AgentExecution)
        .filter(
            AgentExecution.organization_id == current_user.organization_id,
            AgentExecution.agent_id == agent.id,
        )
        .order_by(AgentExecution.created_at.desc())
        .limit(limit)
        .all()
    )
    return {"agent_id": agent.id, "agent_name": agent.name, "items": [_serialize_execution(e) for e in rows]}


@router.post("/{agent_id}/test")
def test_specific_agent(
    agent_id: int,
    payload: AgentTestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.manage")),
):
    repo = TenantRepository(db, AIAgent, current_user.organization_id)
    agent = repo.get_by_id(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="AI Agent not found")
    if agent.status == "paused":
        raise HTTPException(status_code=400, detail=f"{agent.name} is paused. Resume it before testing.")

    return execute_langgraph_chat(
        db=db,
        user=current_user,
        message=payload.prompt,
        forced_agent=agent.slug,
        provider_override=payload.provider or agent.provider,
        model_override=payload.model or agent.model,
    )


@router.post("/{agent_id}/execute")
def execute_agent_compat(
    agent_id: int,
    payload: AgentExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.manage")),
):
    res = test_specific_agent(
        agent_id=agent_id,
        payload=AgentTestRequest(prompt=payload.task_input),
        db=db,
        current_user=current_user,
    )
    ex = db.query(AgentExecution).filter(AgentExecution.id == res["execution_id"]).first()
    return {"execution": _serialize_execution(ex) if ex else res}


@router.patch("/{agent_id}/status")
def update_agent_status(
    agent_id: int,
    payload: AgentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.manage")),
):
    repo = TenantRepository(db, AIAgent, current_user.organization_id)
    agent = repo.get_by_id(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="AI Agent not found")
    agent.status = payload.status
    record_user_audit(
        db,
        current_user,
        action="AGENT_STATUS_CHANGED",
        resource=agent.name,
        details=f"Status -> {payload.status}",
    )
    db.commit()
    return {"id": agent.id, "name": agent.name, "status": agent.status}
