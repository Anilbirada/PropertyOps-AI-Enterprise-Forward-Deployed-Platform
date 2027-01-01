from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import AIAgent, AgentExecution, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import AgentExecuteRequest, AgentStatusUpdate, OrchestrateRequest
from ...services.audit_service import record_user_audit
from ...services.orchestrator.graph import run_multi_agent_orchestration
from ...services.orchestrator.tools import REGISTERED_TOOLS

router = APIRouter(prefix="/agents", tags=["AI Agents & Orchestration"])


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
        "agents": [
            {
                "id": a.id,
                "slug": a.slug,
                "name": a.name,
                "agent_type": a.agent_type,
                "description": a.description,
                "status": a.status,
                "model": a.model,
                "total_executions": a.total_executions,
                "success_rate": a.success_rate,
                "avg_latency_ms": a.avg_latency_ms,
                "capabilities": a.capabilities or [],
                "last_run_at": a.last_run_at.isoformat() if a.last_run_at else None,
            }
            for a in agents
        ],
        "executions": [
            {
                "id": e.id,
                "agent_id": e.agent_id,
                "agent_name": e.agent_name,
                "trigger_input": e.trigger_input,
                "output_summary": e.output_summary,
                "steps_trace": e.steps_trace or [],
                "status": e.status,
                "latency_ms": e.latency_ms,
                "triggered_by": e.triggered_by,
                "created_at": e.created_at.isoformat(),
            }
            for e in executions
        ],
    }


@router.get("/tools")
def list_agent_tools(
    current_user: User = Depends(require_permissions("agents.view")),
):
    return {"tools": REGISTERED_TOOLS, "count": len(REGISTERED_TOOLS)}


@router.get("/metrics")
def agent_observability_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.view")),
):
    org_id = current_user.organization_id
    agents = db.query(AIAgent).filter(AIAgent.organization_id == org_id).all()
    total_runs = sum(a.total_executions for a in agents)
    avg_success = round(sum(a.success_rate for a in agents) / len(agents), 1) if agents else 0.0
    avg_latency = int(sum(a.avg_latency_ms for a in agents) / len(agents)) if agents else 0
    active_count = sum(1 for a in agents if a.status == "active")
    return {
        "total_agents": len(agents),
        "active_agents": active_count,
        "total_executions": total_runs,
        "avg_success_rate": avg_success,
        "avg_latency_ms": avg_latency,
        "registered_tools": len(REGISTERED_TOOLS),
    }


@router.post("/orchestrate")
def orchestrate_multi_agent_goal(
    payload: OrchestrateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.manage")),
):
    """Runs the Phase 5 Multi-Agent Supervisor Graph across specialist agents & live tools."""
    org_id = current_user.organization_id
    state = run_multi_agent_orchestration(
        db=db,
        organization_id=org_id,
        actor_name=current_user.full_name,
        actor_role=current_user.role,
        goal=payload.goal,
        forced_agents=payload.agents,
    )

    # Record execution against the first participating agent (or default agent) for history tracking
    now = datetime.now(timezone.utc)
    participating_agents = (
        db.query(AIAgent)
        .filter(
            AIAgent.organization_id == org_id,
            AIAgent.slug.in_(state.selected_agents),
        )
        .all()
    )
    for ag in participating_agents:
        ag.total_executions += 1
        ag.last_run_at = now
        ag.avg_latency_ms = int((ag.avg_latency_ms * 0.85) + (state.latency_ms * 0.15))

    primary_agent = participating_agents[0] if participating_agents else (
        db.query(AIAgent).filter(AIAgent.organization_id == org_id).first()
    )
    execution_id = None
    if primary_agent:
        exec_row = AgentExecution(
            organization_id=org_id,
            agent_id=primary_agent.id,
            agent_name=f"Multi-Agent Supervisor ({len(state.selected_agents)} agents)",
            trigger_input=state.goal,
            output_summary=state.final_output,
            steps_trace=state.steps_trace,
            status=state.status,
            latency_ms=state.latency_ms,
            triggered_by=current_user.full_name,
        )
        db.add(exec_row)
        db.flush()
        execution_id = exec_row.id

    record_user_audit(
        db,
        current_user,
        action="MULTI_AGENT_ORCHESTRATED",
        resource=f"Supervisor ({', '.join(state.selected_agents)})",
        details=f"Status={state.status}, Tools={len(state.tool_calls)}, ApprovalID={state.approval_id}",
    )
    db.commit()

    return {
        "execution_id": execution_id,
        "goal": state.goal,
        "status": state.status,
        "selected_agents": state.selected_agents,
        "tool_calls": state.tool_calls,
        "steps_trace": state.steps_trace,
        "citations": state.citations,
        "requires_approval": state.requires_approval,
        "approval_id": state.approval_id,
        "final_output": state.final_output,
        "latency_ms": state.latency_ms,
    }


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

    executions = (
        db.query(AgentExecution)
        .filter(
            AgentExecution.organization_id == current_user.organization_id,
            AgentExecution.agent_id == agent.id,
        )
        .order_by(AgentExecution.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "agent_id": agent.id,
        "agent_name": agent.name,
        "items": [
            {
                "id": e.id,
                "agent_id": e.agent_id,
                "agent_name": e.agent_name,
                "trigger_input": e.trigger_input,
                "output_summary": e.output_summary,
                "steps_trace": e.steps_trace or [],
                "status": e.status,
                "latency_ms": e.latency_ms,
                "triggered_by": e.triggered_by,
                "created_at": e.created_at.isoformat(),
            }
            for e in executions
        ],
    }


@router.post("/{agent_id}/execute")
def execute_agent(
    agent_id: int,
    payload: AgentExecuteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents.manage")),
):
    repo = TenantRepository(db, AIAgent, current_user.organization_id)
    agent = repo.get_by_id(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="AI Agent not found")
    if agent.status == "paused":
        raise HTTPException(status_code=400, detail=f"{agent.name} is paused. Resume it before executing.")

    state = run_multi_agent_orchestration(
        db=db,
        organization_id=current_user.organization_id,
        actor_name=current_user.full_name,
        actor_role=current_user.role,
        goal=payload.task_input.strip(),
        forced_agents=[agent.slug],
    )
    execution = AgentExecution(
        organization_id=current_user.organization_id,
        agent_id=agent.id,
        agent_name=agent.name,
        trigger_input=payload.task_input.strip(),
        output_summary=state.final_output,
        steps_trace=state.steps_trace,
        status=state.status,
        latency_ms=state.latency_ms,
        triggered_by=current_user.full_name,
    )
    db.add(execution)
    agent.total_executions += 1
    agent.last_run_at = datetime.now(timezone.utc)
    agent.avg_latency_ms = int((agent.avg_latency_ms * 0.8) + (state.latency_ms * 0.2))

    record_user_audit(
        db,
        current_user,
        action="AGENT_EXECUTED",
        resource=agent.name,
        details=f"Executed: {payload.task_input[:120]}",
    )
    db.commit()
    db.refresh(execution)

    return {
        "execution": {
            "id": execution.id,
            "agent_id": execution.agent_id,
            "agent_name": execution.agent_name,
            "trigger_input": execution.trigger_input,
            "output_summary": execution.output_summary,
            "steps_trace": execution.steps_trace,
            "status": execution.status,
            "latency_ms": execution.latency_ms,
            "triggered_by": execution.triggered_by,
            "created_at": execution.created_at.isoformat(),
        }
    }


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
