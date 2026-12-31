from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import ApprovalRequest, AuditLog, User, WorkflowRun
from ..schemas import ApprovalDecision

router = APIRouter(prefix="/approvals", tags=["Approval Centre"])


@router.get("")
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(ApprovalRequest)
    if status_filter and status_filter != "all":
        q = q.filter(ApprovalRequest.status == status_filter)
    if category and category != "all":
        q = q.filter(ApprovalRequest.category == category)

    items = q.order_by(ApprovalRequest.created_at.desc()).all()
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
            "pending": db.query(ApprovalRequest).filter(ApprovalRequest.status == "pending").count(),
            "approved": db.query(ApprovalRequest).filter(ApprovalRequest.status == "approved").count(),
            "rejected": db.query(ApprovalRequest).filter(ApprovalRequest.status == "rejected").count(),
        },
    }


@router.post("/{approval_id}/decide")
def decide_approval(
    approval_id: int,
    payload: ApprovalDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if item.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is already {item.status}")

    now = datetime.now(timezone.utc)
    item.status = payload.decision
    item.reviewer_name = current_user.full_name
    item.decision_notes = payload.notes.strip() or f"{payload.decision.title()} by {current_user.full_name}"
    item.reviewed_at = now

    trail = list(item.audit_trail or [])
    trail.append(
        {
            "action": payload.decision,
            "actor": current_user.full_name,
            "note": item.decision_notes,
            "timestamp": now.isoformat(),
        }
    )
    item.audit_trail = trail

    # Sync any linked workflow run
    linked_run = db.query(WorkflowRun).filter(WorkflowRun.approval_id == item.id).first()
    if linked_run:
        linked_run.status = "completed" if payload.decision == "approved" else "rejected"
        linked_run.completed_at = now

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action=f"APPROVAL_{payload.decision.upper()}",
            resource=f"Approval #{item.id} ({item.title[:60]})",
            details=item.decision_notes,
        )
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
