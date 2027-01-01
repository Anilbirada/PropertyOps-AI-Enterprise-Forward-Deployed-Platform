from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import ApprovalRequest, User, WorkflowExecution
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import ApprovalActionNotes
from ...services.audit_service import record_user_audit

router = APIRouter(prefix="/approvals", tags=["Approval Centre"])


def _process_decision(
    db: Session,
    current_user: User,
    approval_id: int,
    decision: str,
    notes: str,
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if item.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is already {item.status}")

    now = datetime.now(timezone.utc)
    item.status = decision
    item.reviewer_name = current_user.full_name
    item.decision_notes = notes.strip() or f"{decision.title()} by {current_user.full_name}"
    item.reviewed_at = now

    trail = list(item.audit_trail or [])
    trail.append(
        {
            "action": decision,
            "actor": current_user.full_name,
            "note": item.decision_notes,
            "timestamp": now.isoformat(),
        }
    )
    item.audit_trail = trail

    linked_exec = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.organization_id == current_user.organization_id,
            WorkflowExecution.approval_id == item.id,
        )
        .first()
    )
    if linked_exec:
        linked_exec.status = "completed" if decision == "approved" else "rejected"
        linked_exec.completed_at = now

    record_user_audit(
        db,
        current_user,
        action=f"APPROVAL_{decision.upper()}",
        resource=f"Approval #{item.id} ({item.title[:60]})",
        details=item.decision_notes,
    )
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "status": item.status,
        "reviewer_name": item.reviewer_name,
        "decision_notes": item.decision_notes,
        "reviewed_at": item.reviewed_at.isoformat(),
    }


@router.get("")
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    q = repo.base_query()
    if status_filter and status_filter != "all":
        q = q.filter(ApprovalRequest.status == status_filter)
    if category and category != "all":
        q = q.filter(ApprovalRequest.category == category)

    items = q.order_by(ApprovalRequest.created_at.desc()).all()
    base = repo.base_query()
    return {
        "items": [
            {
                "id": a.id,
                "title": a.title,
                "category": a.category,
                "description": a.description,
                "requested_by": a.requested_by,
                "reviewer_name": a.reviewer_name,
                "priority": a.priority,
                "amount": a.amount,
                "status": a.status,
                "decision_notes": a.decision_notes,
                "audit_trail": a.audit_trail or [],
                "created_at": a.created_at.isoformat(),
                "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
            }
            for a in items
        ],
        "summary": {
            "pending": base.filter(ApprovalRequest.status == "pending").count(),
            "approved": base.filter(ApprovalRequest.status == "approved").count(),
            "rejected": base.filter(ApprovalRequest.status == "rejected").count(),
        },
    }


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: int,
    payload: ApprovalActionNotes | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.manage")),
):
    return _process_decision(db, current_user, approval_id, "approved", payload.notes if payload else "")


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: int,
    payload: ApprovalActionNotes | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.manage")),
):
    return _process_decision(db, current_user, approval_id, "rejected", payload.notes if payload else "")
