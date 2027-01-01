from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import ApprovalRequest, User, Workflow, WorkflowExecution
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import WorkflowCreate, WorkflowRunRequest
from ...services.audit_service import record_user_audit

router = APIRouter(prefix="/workflows", tags=["Workflow Automation"])


@router.get("")
def list_workflows(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.view")),
):
    org_id = current_user.organization_id
    wfs = db.query(Workflow).filter(Workflow.organization_id == org_id).order_by(Workflow.created_at.desc()).all()
    runs = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.organization_id == org_id)
        .order_by(WorkflowExecution.started_at.desc())
        .limit(25)
        .all()
    )
    return {
        "workflows": [
            {
                "id": w.id,
                "name": w.name,
                "description": w.description,
                "trigger_type": w.trigger_type,
                "assigned_role": w.assigned_role,
                "requires_approval": w.requires_approval,
                "status": w.status,
                "steps": w.steps or [],
                "run_count": w.run_count,
                "success_rate": w.success_rate,
                "created_by": w.created_by,
                "created_at": w.created_at.isoformat(),
            }
            for w in wfs
        ],
        "runs": [
            {
                "id": r.id,
                "workflow_id": r.workflow_id,
                "workflow_name": r.workflow_name,
                "status": r.status,
                "triggered_by": r.triggered_by,
                "assigned_to": r.assigned_to,
                "context_summary": r.context_summary,
                "approval_id": r.approval_id,
                "started_at": r.started_at.isoformat(),
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            }
            for r in runs
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("workflows.manage")),
):
    default_steps = payload.steps or [
        {"step": 1, "action": "Ingest operational event", "agent": "Workflow Automation Agent"},
        {"step": 2, "action": "Verify policy & SLA compliance", "agent": "Knowledge Retrieval Agent"},
        {"step": 3, "action": "Assign task & notify stakeholders", "agent": "Integration Agent"},
    ]
    wf = Workflow(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        trigger_type=payload.trigger_type,
        assigned_role=payload.assigned_role,
        requires_approval=payload.requires_approval,
        status="active",
        steps=default_steps,
        created_by=current_user.full_name,
    )
    db.add(wf)
    db.flush()
    record_user_audit(
        db,
        current_user,
        action="WORKFLOW_CREATED",
        resource=f"Workflow #{wf.id} ({wf.name})",
        details=f"Trigger={wf.trigger_type}, Approval={wf.requires_approval}",
    )
    db.commit()
    db.refresh(wf)
    return {"id": wf.id, "name": wf.name, "status": wf.status}


@router.post("/{workflow_id}/run")
def run_workflow(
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
    wf.run_count += 1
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
