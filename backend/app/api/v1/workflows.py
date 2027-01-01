from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import (
    ApprovalRequest,
    User,
    Workflow,
    WorkflowExecution,
    WorkflowExecutionLog,
    WorkflowExecutionStep,
    WorkflowSchedule,
    WorkflowVersion,
)
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import (
    WorkflowCreate,
    WorkflowExecuteRequest,
    WorkflowRunRequest,
    WorkflowUpdate,
    WorkflowValidateRequest,
)
from ...services.audit_service import record_user_audit
from ...services.workflow_engine.runner import (
    execute_workflow_background,
    execute_workflow_sync,
    sync_workflow_version_artifacts,
)
from ...services.workflow_engine.templates import WORKFLOW_TEMPLATES
from ...services.workflow_engine.validator import validate_workflow_graph

router = APIRouter(prefix="/workflows", tags=["Workflow Automation"])
executions_router = APIRouter(prefix="/workflow-executions", tags=["Workflow Executions"])


def _default_graph_for_workflow(name: str, requires_approval: bool) -> Dict[str, Any]:
    nodes = [
        {"id": "n_input", "type": "input", "label": "Workflow Input", "position": {"x": 50, "y": 140}, "config": {}},
        {"id": "n_agent", "type": "ai_agent", "label": "AI Operations Agent", "position": {"x": 310, "y": 140}, "config": {"agent_slug": "customer-support-agent"}},
    ]
    edges = [{"id": "e1", "source": "n_input", "target": "n_agent", "label": "default"}]
    if requires_approval:
        nodes.append({"id": "n_approval", "type": "approval_required", "label": "Human Approval Gate", "position": {"x": 570, "y": 140}, "config": {"required_action": f"Approve {name}"}})
        nodes.append({"id": "n_end", "type": "end", "label": "Complete", "position": {"x": 830, "y": 140}, "config": {}})
        edges.append({"id": "e2", "source": "n_agent", "target": "n_approval", "label": "default"})
        edges.append({"id": "e3", "source": "n_approval", "target": "n_end", "label": "approved"})
    else:
        nodes.append({"id": "n_end", "type": "end", "label": "Complete", "position": {"x": 570, "y": 140}, "config": {}})
        edges.append({"id": "e2", "source": "n_agent", "target": "n_end", "label": "default"})
    return {"nodes": nodes, "edges": edges}


def _serialize_workflow(w: Workflow) -> Dict[str, Any]:
    return {
        "id": w.id,
        "name": w.name,
        "description": w.description,
        "category": w.category or "operations",
        "trigger_type": w.trigger_type,
        "trigger_config": w.trigger_config or {},
        "assigned_role": w.assigned_role,
        "requires_approval": w.requires_approval,
        "status": w.status,
        "current_version": w.current_version or 1,
        "is_template": bool(w.is_template),
        "steps": w.steps or [],
        "graph_json": w.graph_json or _default_graph_for_workflow(w.name, w.requires_approval),
        "run_count": w.run_count or 0,
        "success_rate": w.success_rate or 100.0,
        "created_by": w.created_by,
        "created_at": w.created_at.isoformat() if w.created_at else None,
        "updated_at": w.updated_at.isoformat() if w.updated_at else None,
    }


def _serialize_execution(r: WorkflowExecution) -> Dict[str, Any]:
    return {
        "id": r.id,
        "workflow_id": r.workflow_id,
        "workflow_name": r.workflow_name,
        "version_number": r.version_number or 1,
        "trigger_type": r.trigger_type or "manual",
        "event_key": r.event_key or "",
        "idempotency_key": r.idempotency_key or "",
        "current_node_id": r.current_node_id or "",
        "status": r.status,
        "triggered_by": r.triggered_by,
        "assigned_to": r.assigned_to,
        "context_summary": r.context_summary,
        "input_json": r.input_json or {},
        "output_json": r.output_json or {},
        "approval_id": r.approval_id,
        "duration_ms": r.duration_ms or 0,
        "retry_count": r.retry_count or 0,
        "is_cancelled": bool(r.is_cancelled),
        "error_message": r.error_message or "",
        "scheduled_for": r.scheduled_for.isoformat() if r.scheduled_for else None,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
    }


# ---------------------------------------------------------------------------
# Static routes MUST come before /{workflow_id}
# ---------------------------------------------------------------------------
@router.get("/templates")
def list_workflow_templates(
    current_user: User = Depends(require_permissions("workflows.view")),
):
    return {"templates": WORKFLOW_TEMPLATES}


@router.get("/stats")
def get_workflow_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    org_id = current_user.organization_id
    wfs = db.query(Workflow).filter(Workflow.organization_id == org_id).all()
    execs = db.query(WorkflowExecution).filter(WorkflowExecution.organization_id == org_id).all()
    return {
        "total_workflows": len(wfs),
        "active_workflows": sum(1 for w in wfs if w.status == "active"),
        "draft_workflows": sum(1 for w in wfs if w.status == "draft"),
        "paused_workflows": sum(1 for w in wfs if w.status == "paused"),
        "running_executions": sum(1 for e in execs if e.status in ("running", "queued", "scheduled", "awaiting_approval")),
        "completed_executions": sum(1 for e in execs if e.status == "completed"),
        "failed_executions": sum(1 for e in execs if e.status == "failed"),
        "total_executions": len(execs),
    }


# ---------------------------------------------------------------------------
# Workflow CRUD & Lifecycle
# ---------------------------------------------------------------------------
@router.get("")
def list_workflows(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    trigger_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    org_id = current_user.organization_id
    q = db.query(Workflow).filter(Workflow.organization_id == org_id)
    if status_filter:
        q = q.filter(Workflow.status == status_filter)
    if trigger_type:
        q = q.filter(Workflow.trigger_type == trigger_type)
    wfs = q.order_by(Workflow.created_at.desc()).all()
    runs = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.organization_id == org_id)
        .order_by(WorkflowExecution.started_at.desc())
        .limit(50)
        .all()
    )
    return {
        "workflows": [_serialize_workflow(w) for w in wfs],
        "runs": [_serialize_execution(r) for r in runs],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    graph = payload.graph_json or _default_graph_for_workflow(payload.name.strip(), payload.requires_approval)
    validation = validate_workflow_graph(graph, payload.trigger_type)
    if not validation["valid"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "Invalid workflow definition", "errors": validation["errors"]},
        )

    default_steps = payload.steps or [
        {"step": idx + 1, "action": n.get("label") or n.get("id"), "type": n.get("type")}
        for idx, n in enumerate(graph.get("nodes", []))
    ]
    wf = Workflow(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        category=payload.category,
        trigger_type=payload.trigger_type,
        trigger_config=payload.trigger_config or {},
        assigned_role=payload.assigned_role,
        requires_approval=payload.requires_approval,
        status=payload.status,
        current_version=1,
        steps=default_steps,
        graph_json=graph,
        created_by=current_user.full_name,
    )
    db.add(wf)
    db.flush()

    sync_workflow_version_artifacts(
        db,
        wf,
        graph_json=graph,
        trigger_config=payload.trigger_config or {},
        actor_name=current_user.full_name,
        change_notes=payload.change_notes,
    )

    if payload.trigger_type in ("scheduled", "schedule") and payload.trigger_config.get("cron"):
        db.add(
            WorkflowSchedule(
                organization_id=current_user.organization_id,
                workflow_id=wf.id,
                cron_expression=str(payload.trigger_config.get("cron")),
                is_active=payload.status == "active",
            )
        )

    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_CREATED",
        resource=f"Workflow #{wf.id} ({wf.name})",
        details=f"Trigger={wf.trigger_type}, Version=1, Nodes={len(graph.get('nodes', []))}",
    )
    db.commit()
    db.refresh(wf)
    return _serialize_workflow(wf)


@router.get("/{workflow_id}")
def get_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return _serialize_workflow(wf)


@router.put("/{workflow_id}")
def update_workflow(
    workflow_id: int,
    payload: WorkflowUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    new_trigger = payload.trigger_type if payload.trigger_type is not None else wf.trigger_type
    new_graph = payload.graph_json if payload.graph_json is not None else wf.graph_json

    if new_graph:
        validation = validate_workflow_graph(new_graph, new_trigger)
        if not validation["valid"]:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": "Invalid workflow definition", "errors": validation["errors"]},
            )

    version_bumped = False
    if payload.name is not None:
        wf.name = payload.name.strip()
    if payload.description is not None:
        wf.description = payload.description.strip()
    if payload.category is not None:
        wf.category = payload.category
    if payload.trigger_type is not None:
        wf.trigger_type = payload.trigger_type
        version_bumped = True
    if payload.trigger_config is not None:
        wf.trigger_config = payload.trigger_config
        version_bumped = True
    if payload.assigned_role is not None:
        wf.assigned_role = payload.assigned_role
    if payload.requires_approval is not None:
        wf.requires_approval = payload.requires_approval
    if payload.status is not None:
        wf.status = payload.status
    if payload.steps is not None:
        wf.steps = payload.steps
    if payload.graph_json is not None:
        wf.graph_json = payload.graph_json
        wf.steps = [
            {"step": idx + 1, "action": n.get("label") or n.get("id"), "type": n.get("type")}
            for idx, n in enumerate(payload.graph_json.get("nodes", []))
        ]
        version_bumped = True

    if version_bumped:
        wf.current_version = (wf.current_version or 1) + 1
        sync_workflow_version_artifacts(
            db,
            wf,
            graph_json=wf.graph_json or _default_graph_for_workflow(wf.name, wf.requires_approval),
            trigger_config=wf.trigger_config or {},
            actor_name=current_user.full_name,
            change_notes=payload.change_notes,
        )

    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_UPDATED",
        resource=f"Workflow #{wf.id} ({wf.name})",
        details=f"Version={wf.current_version}, Status={wf.status}",
    )
    db.commit()
    db.refresh(wf)
    return _serialize_workflow(wf)


@router.delete("/{workflow_id}")
def delete_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf_name = wf.name
    db.delete(wf)
    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_DELETED",
        resource=f"Workflow #{workflow_id} ({wf_name})",
        details="Deleted workflow and associated version artifacts",
    )
    db.commit()
    return {"deleted": True, "id": workflow_id}


@router.post("/{workflow_id}/validate")
def validate_workflow_endpoint(
    workflow_id: int,
    payload: Optional[WorkflowValidateRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    graph = (payload.graph_json if payload and payload.graph_json else None) or wf.graph_json or {}
    trig = (payload.trigger_type if payload and payload.trigger_type else None) or wf.trigger_type
    return validate_workflow_graph(graph, trig)


@router.post("/{workflow_id}/activate")
def activate_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf.status = "active"
    record_user_audit(db, current_user, action="WORKFLOW_ACTIVATED", resource=wf.name, details="Status set to active")
    db.commit()
    return {"id": wf.id, "status": wf.status}


@router.post("/{workflow_id}/deactivate")
def deactivate_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf.status = "paused"
    record_user_audit(db, current_user, action="WORKFLOW_DEACTIVATED", resource=wf.name, details="Status set to paused")
    db.commit()
    return {"id": wf.id, "status": wf.status}


@router.post("/{workflow_id}/duplicate", status_code=status.HTTP_201_CREATED)
def duplicate_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    copy_wf = Workflow(
        organization_id=current_user.organization_id,
        name=f"{wf.name} (Copy)",
        description=wf.description,
        category=wf.category,
        trigger_type=wf.trigger_type,
        trigger_config=wf.trigger_config or {},
        assigned_role=wf.assigned_role,
        requires_approval=wf.requires_approval,
        status="draft",
        current_version=1,
        steps=wf.steps or [],
        graph_json=wf.graph_json or {},
        created_by=current_user.full_name,
    )
    db.add(copy_wf)
    db.flush()
    sync_workflow_version_artifacts(
        db,
        copy_wf,
        graph_json=copy_wf.graph_json,
        trigger_config=copy_wf.trigger_config,
        actor_name=current_user.full_name,
        change_notes=f"Duplicated from Workflow #{wf.id}",
    )
    db.commit()
    db.refresh(copy_wf)
    return _serialize_workflow(copy_wf)


@router.get("/{workflow_id}/versions")
def list_workflow_versions(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    versions = (
        db.query(WorkflowVersion)
        .filter(WorkflowVersion.workflow_id == wf.id, WorkflowVersion.organization_id == current_user.organization_id)
        .order_by(WorkflowVersion.version_number.desc())
        .all()
    )
    return {
        "workflow_id": wf.id,
        "current_version": wf.current_version,
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "change_notes": v.change_notes,
                "created_by": v.created_by,
                "node_count": len((v.graph_json or {}).get("nodes", [])),
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ],
    }


@router.get("/{workflow_id}/executions")
def list_workflow_executions(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    execs = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.workflow_id == wf.id,
            WorkflowExecution.organization_id == current_user.organization_id,
        )
        .order_by(WorkflowExecution.started_at.desc())
        .limit(50)
        .all()
    )
    return {"workflow_id": wf.id, "executions": [_serialize_execution(e) for e in execs]}


@router.post("/{workflow_id}/execute")
def execute_workflow_endpoint(
    workflow_id: int,
    payload: WorkflowExecuteRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    if wf.status == "paused":
        raise HTTPException(status_code=409, detail="Cannot execute a paused workflow. Activate it first.")

    # Scheduled future execution
    if payload.scheduled_for and payload.scheduled_for > datetime.now(timezone.utc):
        ex = WorkflowExecution(
            organization_id=current_user.organization_id,
            workflow_id=wf.id,
            workflow_name=wf.name,
            version_number=wf.current_version,
            trigger_type="scheduled",
            event_key=payload.event_key,
            idempotency_key=payload.idempotency_key,
            status="scheduled",
            triggered_by=current_user.full_name,
            assigned_to=wf.assigned_role,
            context_summary=f"Scheduled for {payload.scheduled_for.isoformat()}",
            input_json=payload.input_data,
            output_json={},
            scheduled_for=payload.scheduled_for,
            started_at=datetime.now(timezone.utc),
        )
        db.add(ex)
        db.flush()
        db.add(
            WorkflowSchedule(
                organization_id=current_user.organization_id,
                workflow_id=wf.id,
                cron_expression="once",
                next_run_at=payload.scheduled_for,
                is_active=True,
            )
        )
        record_user_audit(
            db,
            current_user,
            action="WORKFLOW_SCHEDULED",
            resource=wf.name,
            details=f"Scheduled execution #{ex.id} for {payload.scheduled_for.isoformat()}",
        )
        db.commit()
        db.refresh(ex)
        return _serialize_execution(ex)

    # Background non-blocking execution
    if payload.async_mode:
        ex = WorkflowExecution(
            organization_id=current_user.organization_id,
            workflow_id=wf.id,
            workflow_name=wf.name,
            version_number=wf.current_version,
            trigger_type=payload.trigger_type,
            event_key=payload.event_key,
            idempotency_key=payload.idempotency_key,
            status="queued",
            triggered_by=current_user.full_name,
            assigned_to=wf.assigned_role,
            context_summary=f"Queued background execution for {wf.name}",
            input_json=payload.input_data,
            output_json={},
            started_at=datetime.now(timezone.utc),
        )
        db.add(ex)
        db.commit()
        db.refresh(ex)
        background_tasks.add_task(execute_workflow_background, wf.id, current_user.id, payload.input_data, ex.id)
        return _serialize_execution(ex)

    # Synchronous execution
    try:
        ex = execute_workflow_sync(
            db,
            wf,
            current_user,
            input_data=payload.input_data,
            trigger_type=payload.trigger_type,
            idempotency_key=payload.idempotency_key,
            event_key=payload.event_key,
            max_retries=payload.max_retries,
            timeout_seconds=payload.timeout_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_EXECUTED",
        resource=wf.name,
        details=f"Execution #{ex.id} status={ex.status}, duration={ex.duration_ms}ms",
    )
    db.commit()

    steps = (
        db.query(WorkflowExecutionStep)
        .filter(WorkflowExecutionStep.execution_id == ex.id)
        .order_by(WorkflowExecutionStep.step_order.asc())
        .all()
    )
    result = _serialize_execution(ex)
    result["steps"] = [
        {
            "id": s.id,
            "step_order": s.step_order,
            "node_key": s.node_key,
            "node_type": s.node_type,
            "status": s.status,
            "output_json": s.output_json or {},
            "duration_ms": s.duration_ms,
            "retry_attempt": s.retry_attempt,
            "agent_execution_id": s.agent_execution_id,
            "error_message": s.error_message or "",
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in steps
    ]
    return result


# ---------------------------------------------------------------------------
# Backwards-compatible Phase 1-5 endpoints
# ---------------------------------------------------------------------------
@router.post("/{workflow_id}/run")
def run_workflow_legacy(
    workflow_id: int,
    payload: WorkflowRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")

    now = datetime.now(timezone.utc)
    approval_id = None
    run_status = "completed"

    if wf.requires_approval:
        run_status = "awaiting_approval"
        appr = ApprovalRequest(
            organization_id=current_user.organization_id,
            title=f"Workflow Approval: {wf.name}",
            category="Workflow Action",
            description=f"Triggered by {current_user.full_name}. Context: {payload.context_summary}",
            requested_by=current_user.full_name,
            priority="high",
            amount=0.0,
            status="pending",
            audit_trail=[
                {
                    "action": "created",
                    "actor": current_user.full_name,
                    "note": f"Workflow '{wf.name}' requires human approval gate",
                    "timestamp": now.isoformat(),
                }
            ],
        )
        db.add(appr)
        db.flush()
        approval_id = appr.id

    run = WorkflowExecution(
        organization_id=current_user.organization_id,
        workflow_id=wf.id,
        workflow_name=wf.name,
        status=run_status,
        triggered_by=current_user.full_name,
        assigned_to=payload.assigned_to or wf.assigned_role,
        context_summary=payload.context_summary,
        approval_id=approval_id,
        started_at=now,
        completed_at=None if wf.requires_approval else now,
    )
    db.add(run)
    wf.run_count = (wf.run_count or 0) + 1
    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_EXECUTED",
        resource=wf.name,
        details=f"Execution status: {run_status}",
    )
    db.commit()
    db.refresh(run)
    return {"id": run.id, "workflow_name": run.workflow_name, "status": run.status, "approval_id": run.approval_id}


@router.patch("/{workflow_id}/toggle")
def toggle_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    repo = TenantRepository(db, Workflow, current_user.organization_id)
    wf = repo.get_by_id(workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    wf.status = "paused" if wf.status == "active" else "active"
    db.commit()
    return {"id": wf.id, "status": wf.status}


# ---------------------------------------------------------------------------
# Workflow Execution Inspection, Cancellation & Retry (/api/v1/workflow-executions)
# ---------------------------------------------------------------------------
@executions_router.get("/{execution_id}")
def get_workflow_execution(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    ex = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.id == execution_id,
            WorkflowExecution.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not ex:
        raise HTTPException(status_code=404, detail="Workflow execution not found")

    steps = (
        db.query(WorkflowExecutionStep)
        .filter(WorkflowExecutionStep.execution_id == ex.id)
        .order_by(WorkflowExecutionStep.step_order.asc())
        .all()
    )
    logs = (
        db.query(WorkflowExecutionLog)
        .filter(WorkflowExecutionLog.execution_id == ex.id)
        .order_by(WorkflowExecutionLog.id.asc())
        .all()
    )
    data = _serialize_execution(ex)
    data["steps"] = [
        {
            "id": s.id,
            "step_order": s.step_order,
            "node_key": s.node_key,
            "node_type": s.node_type,
            "status": s.status,
            "input_json": s.input_json or {},
            "output_json": s.output_json or {},
            "duration_ms": s.duration_ms,
            "retry_attempt": s.retry_attempt,
            "agent_execution_id": s.agent_execution_id,
            "error_message": s.error_message or "",
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in steps
    ]
    data["logs"] = [
        {
            "id": l.id,
            "level": l.level,
            "node_key": l.node_key,
            "message": l.message,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]
    return data


@executions_router.post("/{execution_id}/cancel")
def cancel_workflow_execution(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    ex = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.id == execution_id,
            WorkflowExecution.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not ex:
        raise HTTPException(status_code=404, detail="Workflow execution not found")
    if ex.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail=f"Execution is already {ex.status}")

    ex.is_cancelled = True
    ex.status = "cancelled"
    ex.completed_at = datetime.now(timezone.utc)
    db.add(
        WorkflowExecutionLog(
            organization_id=current_user.organization_id,
            execution_id=ex.id,
            level="WARN",
            node_key=ex.current_node_id or "",
            message=f"Cancelled by {current_user.full_name}",
        )
    )
    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_EXECUTION_CANCELLED",
        resource=f"Execution #{ex.id} ({ex.workflow_name})",
        details="Execution cancelled via API",
    )
    db.commit()
    db.refresh(ex)
    return _serialize_execution(ex)


@executions_router.post("/{execution_id}/retry")
def retry_workflow_execution(
    execution_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    ex = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.id == execution_id,
            WorkflowExecution.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not ex:
        raise HTTPException(status_code=404, detail="Workflow execution not found")
    wf = (
        db.query(Workflow)
        .filter(Workflow.id == ex.workflow_id, Workflow.organization_id == current_user.organization_id)
        .first()
    )
    if not wf:
        raise HTTPException(status_code=404, detail="Parent workflow not found")

    try:
        retried = execute_workflow_sync(
            db,
            wf,
            current_user,
            input_data=ex.input_json or {},
            trigger_type=ex.trigger_type or "manual",
            existing_execution=ex,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_EXECUTION_RETRIED",
        resource=f"Execution #{retried.id} ({wf.name})",
        details=f"Retry #{retried.retry_count} -> {retried.status}",
    )
    db.commit()
    return _serialize_execution(retried)
