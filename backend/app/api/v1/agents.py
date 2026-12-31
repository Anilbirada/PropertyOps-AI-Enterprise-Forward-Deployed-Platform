from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import AIAgent, AgentExecution, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import AgentExecuteRequest, AgentStatusUpdate
from ...services.agent_service import execute_specialized_agent
from ...services.audit_service import record_user_audit

router = APIRouter(prefix="/agents", tags=["AI Agents"])


@router.get("")
def list_agents(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents:read")),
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


@router.get("/{agent_id}/executions")
def list_agent_executions(
    agent_id: int,
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("agents:read")),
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
    current_user: User = Depends(require_permissions("agents:execute")),
):
    repo = TenantRepository(db, AIAgent, current_user.organization_id)
    agent = repo.get_by_id(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="AI Agent not found")
    if agent.status == "paused":
        raise HTTPException(status_code=400, detail=f"{agent.name} is paused. Resume it before executing.")

    result = execute_specialized_agent(db, current_user.organization_id, agent.slug, payload.task_input.strip())
    execution = AgentExecution(
        organization_id=current_user.organization_id,
        agent_id=agent.id,
        agent_name=agent.name,
        trigger_input=payload.task_input.strip(),
        output_summary=result["output_summary"],
        steps_trace=result["steps_trace"],
        status=result["status"],
        latency_ms=result["latency_ms"],
        triggered_by=current_user.full_name,
    )
    db.add(execution)
    agent.total_executions += 1
    agent.last_run_at = datetime.now(timezone.utc)
    agent.avg_latency_ms = int((agent.avg_latency_ms * 0.8) + (result["latency_ms"] * 0.2))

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
    current_user: User = Depends(require_permissions("agents:execute")),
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
