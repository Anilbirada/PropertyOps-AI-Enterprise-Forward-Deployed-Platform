from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import ApprovalAssignment, ApprovalComment, ApprovalHistory, ApprovalRequest, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import ApprovalActionNotes, ApprovalCommentCreate, ApprovalCreate, ApprovalInfoRequest
from ...services.approvals.engine import (
    create_approval_request,
    ensure_org_policies_seeded,
    process_approval_decision,
    request_more_information,
)

router = APIRouter(prefix="/approvals", tags=["Approval Centre"])


def _serialize_approval(a: ApprovalRequest) -> Dict[str, Any]:
    return {
        "id": a.id,
        "organization_id": a.organization_id,
        "title": a.title,
        "category": a.category,
        "description": a.description,
        "requested_by": a.requested_by,
        "requested_by_user_id": a.requested_by_user_id,
        "assigned_approver_id": a.assigned_approver_id,
        "reviewer_name": a.reviewer_name,
        "priority": a.priority,
        "risk_level": a.risk_level or "medium",
        "amount": a.amount,
        "status": a.status,
        "proposed_action": a.proposed_action or {},
        "ai_explanation": a.ai_explanation or "",
        "supporting_documents": a.supporting_documents or [],
        "business_impact": a.business_impact or "",
        "workflow_execution_id": a.workflow_execution_id,
        "expires_at": a.expires_at.isoformat() if a.expires_at else None,
        "escalated_to": a.escalated_to or "",
        "execution_verified": bool(a.execution_verified),
        "external_operation_id": a.external_operation_id or "",
        "decision_notes": a.decision_notes,
        "audit_trail": a.audit_trail or [],
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "reviewed_at": a.reviewed_at.isoformat() if a.reviewed_at else None,
    }


# ---------------------------------------------------------------------------
# Static routes MUST come before /{approval_id}
# ---------------------------------------------------------------------------
@router.get("/stats")
def get_approval_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    items = repo.base_query().all()
    now = datetime.now(timezone.utc)

    # Auto-mark expired pending items for accurate dashboard metrics
    changed = False
    for a in items:
        if a.status in ("pending", "info_requested") and a.expires_at:
            exp = a.expires_at if a.expires_at.tzinfo else a.expires_at.replace(tzinfo=timezone.utc)
            if exp < now:
                a.status = "expired"
                changed = True
    if changed:
        db.commit()

    durations = []
    for a in items:
        if a.reviewed_at and a.created_at:
            c = a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)
            r = a.reviewed_at if a.reviewed_at.tzinfo else a.reviewed_at.replace(tzinfo=timezone.utc)
            durations.append(max(0.0, (r - c).total_seconds() / 60.0))

    avg_mins = round(sum(durations) / len(durations), 1) if durations else 0.0
    return {
        "total": len(items),
        "pending": sum(1 for a in items if a.status in ("pending", "info_requested")),
        "approved": sum(1 for a in items if a.status == "approved"),
        "rejected": sum(1 for a in items if a.status == "rejected"),
        "expired": sum(1 for a in items if a.status == "expired"),
        "average_approval_minutes": avg_mins,
    }


@router.get("/policies")
def list_approval_policies(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    policies = ensure_org_policies_seeded(db, current_user.organization_id)
    db.commit()
    return {
        "policies": [
            {
                "id": p.id,
                "category": p.category,
                "display_name": p.display_name,
                "default_risk_level": p.default_risk_level,
                "allowed_roles": p.allowed_roles or [],
                "prevent_self_approval": bool(p.prevent_self_approval),
                "require_confirmation": bool(p.require_confirmation),
                "expiry_hours": p.expiry_hours,
                "escalation_role": p.escalation_role,
                "is_active": bool(p.is_active),
            }
            for p in policies
        ]
    }


@router.get("")
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    query = repo.base_query()
    if status_filter and status_filter != "all":
        query = query.filter(ApprovalRequest.status == status_filter)
    if category and category != "all":
        query = query.filter(ApprovalRequest.category == category)
    if risk_level and risk_level != "all":
        query = query.filter(ApprovalRequest.risk_level == risk_level)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            (ApprovalRequest.title.ilike(like))
            | (ApprovalRequest.description.ilike(like))
            | (ApprovalRequest.requested_by.ilike(like))
        )

    items = query.order_by(ApprovalRequest.created_at.desc()).all()
    base = repo.base_query()
    return {
        "items": [_serialize_approval(a) for a in items],
        "summary": {
            "total": base.count(),
            "pending": base.filter(ApprovalRequest.status.in_(["pending", "info_requested"])).count(),
            "approved": base.filter(ApprovalRequest.status == "approved").count(),
            "rejected": base.filter(ApprovalRequest.status == "rejected").count(),
            "expired": base.filter(ApprovalRequest.status == "expired").count(),
        },
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_approval_endpoint(
    payload: ApprovalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    req = create_approval_request(
        db=db,
        org_id=current_user.organization_id,
        requester_name=current_user.full_name,
        requested_by_user_id=current_user.id,
        title=payload.title.strip(),
        category=payload.category,
        description=payload.description.strip(),
        risk_level=payload.risk_level,
        priority=payload.priority,
        amount=payload.amount,
        proposed_action=payload.proposed_action,
        ai_explanation=payload.ai_explanation,
        supporting_documents=payload.supporting_documents,
        business_impact=payload.business_impact,
        assigned_approver_id=payload.assigned_approver_id,
        workflow_execution_id=payload.workflow_execution_id,
        expiry_hours=payload.expiry_hours,
    )
    db.commit()
    db.refresh(req)
    return _serialize_approval(req)


@router.get("/{approval_id}")
def get_approval_detail(
    approval_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")

    comments = (
        db.query(ApprovalComment)
        .filter(
            ApprovalComment.approval_request_id == item.id,
            ApprovalComment.organization_id == current_user.organization_id,
        )
        .order_by(ApprovalComment.created_at.asc())
        .all()
    )
    history = (
        db.query(ApprovalHistory)
        .filter(
            ApprovalHistory.approval_request_id == item.id,
            ApprovalHistory.organization_id == current_user.organization_id,
        )
        .order_by(ApprovalHistory.id.asc())
        .all()
    )
    assignments = (
        db.query(ApprovalAssignment)
        .filter(
            ApprovalAssignment.approval_request_id == item.id,
            ApprovalAssignment.organization_id == current_user.organization_id,
        )
        .all()
    )
    data = _serialize_approval(item)
    data["comments"] = [
        {
            "id": c.id,
            "author_name": c.author_name,
            "comment_type": c.comment_type,
            "body": c.body,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in comments
    ]
    data["history"] = [
        {
            "id": h.id,
            "actor_name": h.actor_name,
            "actor_role": h.actor_role,
            "action": h.action,
            "details": h.details,
            "metadata": h.metadata_json or {},
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in history
    ]
    data["assignments"] = [
        {
            "id": a.id,
            "assignee_user_id": a.assignee_user_id,
            "assignee_role": a.assignee_role,
            "status": a.status,
        }
        for a in assignments
    ]
    return data


@router.get("/{approval_id}/history")
def get_approval_history(
    approval_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    history = (
        db.query(ApprovalHistory)
        .filter(
            ApprovalHistory.approval_request_id == item.id,
            ApprovalHistory.organization_id == current_user.organization_id,
        )
        .order_by(ApprovalHistory.id.asc())
        .all()
    )
    return {
        "approval_id": item.id,
        "history": [
            {
                "id": h.id,
                "actor_name": h.actor_name,
                "actor_role": h.actor_role,
                "action": h.action,
                "details": h.details,
                "metadata": h.metadata_json or {},
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@router.post("/{approval_id}/approve")
def approve_request(
    approval_id: int,
    payload: ApprovalActionNotes | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.manage")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return process_approval_decision(db, current_user, item, "approved", payload.notes if payload else "")


@router.post("/{approval_id}/reject")
def reject_request(
    approval_id: int,
    payload: ApprovalActionNotes | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.manage")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return process_approval_decision(db, current_user, item, "rejected", payload.notes if payload else "")


@router.post("/{approval_id}/request-information")
def request_information_endpoint(
    approval_id: int,
    payload: ApprovalInfoRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.manage")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return request_more_information(db, current_user, item, payload.question)


@router.post("/{approval_id}/comments", status_code=status.HTTP_201_CREATED)
def add_approval_comment(
    approval_id: int,
    payload: ApprovalCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("approvals.view")),
):
    repo = TenantRepository(db, ApprovalRequest, current_user.organization_id)
    item = repo.get_by_id(approval_id)
    if not item:
        raise HTTPException(status_code=404, detail="Approval request not found")
    comm = ApprovalComment(
        organization_id=current_user.organization_id,
        approval_request_id=item.id,
        author_user_id=current_user.id,
        author_name=current_user.full_name,
        comment_type="comment",
        body=payload.body.strip(),
    )
    db.add(comm)
    db.commit()
    db.refresh(comm)
    return {
        "id": comm.id,
        "author_name": comm.author_name,
        "body": comm.body,
        "created_at": comm.created_at.isoformat() if comm.created_at else None,
    }
