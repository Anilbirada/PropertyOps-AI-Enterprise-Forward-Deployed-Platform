from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import ApprovalRequest, MaintenanceTicket, Organization, Property, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import TicketCreate, TicketMessageCreate, TicketOut, TicketUpdate
from ...services.audit_service import create_notification, record_user_audit
from ...utils.pagination import paginate_query

router = APIRouter(prefix="/tickets", tags=["Maintenance Tickets"])


@router.get("")
def list_tickets(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("tickets.view")),
):
    repo = TenantRepository(db, MaintenanceTicket, current_user.organization_id)
    q = repo.base_query()
    if current_user.role == "customer":
        q = q.filter(MaintenanceTicket.created_by_user_id == current_user.id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                MaintenanceTicket.ticket_number.ilike(term),
                MaintenanceTicket.title.ilike(term),
                MaintenanceTicket.property_name.ilike(term),
                MaintenanceTicket.assigned_to.ilike(term),
            )
        )
    if status_filter and status_filter != "all":
        q = q.filter(MaintenanceTicket.status == status_filter)
    if priority and priority != "all":
        q = q.filter(MaintenanceTicket.priority == priority)

    result = paginate_query(q.order_by(MaintenanceTicket.created_at.desc()), page, page_size)
    result["items"] = [TicketOut.model_validate(t) for t in result["items"]]
    return result


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("tickets.view")),
):
    repo = TenantRepository(db, MaintenanceTicket, current_user.organization_id)
    ticket = repo.get_by_id(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found")
    if current_user.role == "customer" and ticket.created_by_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to another customer's ticket")
    return TicketOut.model_validate(ticket)


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("tickets.create")),
):
    org_id = current_user.organization_id
    repo = TenantRepository(db, MaintenanceTicket, org_id)
    org = db.query(Organization).filter(Organization.id == org_id).first()
    threshold = org.ai_auto_approve_threshold if org else 2500.0

    count = repo.count() + 1046
    ticket_number = f"MNT-2026-{count}"
    data = payload.model_dump()

    if data.get("property_id"):
        prop = TenantRepository(db, Property, org_id).get_by_id(data["property_id"])
        if not prop:
            raise HTTPException(status_code=404, detail="Referenced property not found in organization")
        if not data.get("property_name"):
            data["property_name"] = prop.name
        if not data.get("customer_name"):
            data["customer_name"] = prop.owner_name

    initial_status = (
        "pending_approval"
        if data.get("estimated_cost", 0) > threshold
        else ("assigned" if data.get("assigned_to") and data["assigned_to"] != "Unassigned" else "open")
    )
    ticket = MaintenanceTicket(
        organization_id=org_id,
        created_by_user_id=current_user.id,
        ticket_number=ticket_number,
        status=initial_status,
        messages=[
            {
                "sender": current_user.full_name,
                "role": "staff",
                "text": f"Ticket created ({data['priority']} priority). {data.get('description', '')}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ],
        **data,
    )
    db.add(ticket)
    db.flush()

    if ticket.estimated_cost > threshold:
        db.add(
            ApprovalRequest(
                organization_id=org_id,
                title=f"Approve ${ticket.estimated_cost:,.0f} Maintenance: {ticket.title}",
                category="Maintenance Spend",
                description=f"Auto-routed from ticket {ticket.ticket_number} at {ticket.property_name or 'Asset'}.",
                requested_by=current_user.full_name,
                priority=ticket.priority,
                amount=ticket.estimated_cost,
                status="pending",
                audit_trail=[
                    {
                        "action": "created",
                        "actor": current_user.full_name,
                        "note": f"Exceeded ${threshold:,.0f} organization auto-approval threshold",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                ],
            )
        )
        create_notification(
            db,
            organization_id=org_id,
            title=f"Approval Needed: {ticket.ticket_number}",
            message=f"Estimated cost ${ticket.estimated_cost:,.0f} exceeds auto-approval threshold.",
            severity="warning",
            link_path="/approvals",
        )

    record_user_audit(
        db,
        current_user,
        action="TICKET_CREATED",
        resource=f"Ticket {ticket.ticket_number}",
        details=f"{ticket.title} ({ticket.priority})",
    )
    db.commit()
    db.refresh(ticket)
    return TicketOut.model_validate(ticket)


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("tickets.manage")),
):
    repo = TenantRepository(db, MaintenanceTicket, current_user.organization_id)
    ticket = repo.get_by_id(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(ticket, k, v)

    record_user_audit(
        db,
        current_user,
        action="TICKET_UPDATED",
        resource=f"Ticket {ticket.ticket_number}",
        details=f"Updated: {', '.join(updates.keys())}",
    )
    db.commit()
    db.refresh(ticket)
    return TicketOut.model_validate(ticket)


@router.post("/{ticket_id}/messages", response_model=TicketOut)
def add_ticket_message(
    ticket_id: int,
    payload: TicketMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("tickets.view")),
):
    repo = TenantRepository(db, MaintenanceTicket, current_user.organization_id)
    ticket = repo.get_by_id(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found")
    if current_user.role == "customer" and ticket.created_by_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to another customer's ticket")

    msgs = list(ticket.messages or [])
    msgs.append(
        {
            "sender": current_user.full_name,
            "role": "staff",
            "text": payload.text.strip(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    ticket.messages = msgs
    db.commit()
    db.refresh(ticket)
    return TicketOut.model_validate(ticket)
