from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import ApprovalRequest, AuditLog, MaintenanceTicket, Property, User
from ..schemas import TicketCreate, TicketMessageCreate, TicketOut, TicketUpdate

router = APIRouter(prefix="/maintenance", tags=["Maintenance & Support"])


@router.get("")
def list_tickets(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(MaintenanceTicket)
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

    total = q.count()
    items = (
        q.order_by(MaintenanceTicket.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [TicketOut.model_validate(t) for t in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = db.query(MaintenanceTicket).count() + 1046
    ticket_number = f"MNT-2026-{count}"
    data = payload.model_dump()
    if data.get("property_id") and not data.get("property_name"):
        prop = db.query(Property).filter(Property.id == data["property_id"]).first()
        if prop:
            data["property_name"] = prop.name
            if not data.get("customer_name"):
                data["customer_name"] = prop.owner_name

    initial_status = "pending_approval" if data.get("estimated_cost", 0) > 2500 else (
        "assigned" if data.get("assigned_to") and data["assigned_to"] != "Unassigned" else "open"
    )
    ticket = MaintenanceTicket(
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

    # Auto-create approval request if spend > $2,500
    if ticket.estimated_cost > 2500:
        db.add(
            ApprovalRequest(
                title=f"Approve ${ticket.estimated_cost:,.0f} Maintenance: {ticket.title}",
                category="Maintenance Spend",
                description=f"Auto-routed from ticket {ticket.ticket_number} at {ticket.property_name or 'Portfolio Asset'}.",
                requested_by=current_user.full_name,
                priority=ticket.priority,
                amount=ticket.estimated_cost,
                status="pending",
                audit_trail=[
                    {
                        "action": "created",
                        "actor": current_user.full_name,
                        "note": "Exceeded $2,500 auto-approval policy",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                ],
            )
        )

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="TICKET_CREATED",
            resource=f"Ticket {ticket.ticket_number}",
            details=f"{ticket.title} ({ticket.priority})",
        )
    )
    db.commit()
    db.refresh(ticket)
    return TicketOut.model_validate(ticket)


@router.put("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.query(MaintenanceTicket).filter(MaintenanceTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(ticket, k, v)

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="TICKET_UPDATED",
            resource=f"Ticket {ticket.ticket_number}",
            details=f"Updated fields: {', '.join(updates.keys())}",
        )
    )
    db.commit()
    db.refresh(ticket)
    return TicketOut.model_validate(ticket)


@router.post("/{ticket_id}/messages", response_model=TicketOut)
def add_ticket_message(
    ticket_id: int,
    payload: TicketMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = db.query(MaintenanceTicket).filter(MaintenanceTicket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Maintenance ticket not found")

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
