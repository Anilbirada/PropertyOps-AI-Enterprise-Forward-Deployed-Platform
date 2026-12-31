from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import AuditLog, Customer, User
from ..schemas import CustomerCreate, CustomerOut, CustomerUpdate

router = APIRouter(prefix="/customers", tags=["Customer Management"])


@router.get("")
def list_customers(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    segment: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Customer)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Customer.name.ilike(term),
                Customer.company.ilike(term),
                Customer.email.ilike(term),
                Customer.account_manager.ilike(term),
            )
        )
    if status_filter and status_filter != "all":
        q = q.filter(Customer.status == status_filter)
    if segment and segment != "all":
        q = q.filter(Customer.segment == segment)

    total = q.count()
    items = (
        q.order_by(Customer.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [CustomerOut.model_validate(c) for c in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return CustomerOut.model_validate(customer)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if db.query(Customer).filter(Customer.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Customer with this email already exists")

    data = payload.model_dump()
    data["email"] = data["email"].lower()
    customer = Customer(**data)
    db.add(customer)
    db.flush()
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="CUSTOMER_CREATED",
            resource=f"Customer #{customer.id} ({customer.company})",
            details=f"Added enterprise account {customer.name} ({customer.tier})",
        )
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"]:
        updates["email"] = updates["email"].lower()
    for k, v in updates.items():
        setattr(customer, k, v)

    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="CUSTOMER_UPDATED",
            resource=f"Customer #{customer.id} ({customer.company})",
            details=f"Updated fields: {', '.join(updates.keys())}",
        )
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.delete("/{customer_id}", status_code=status.HTTP_200_OK)
def delete_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    company = customer.company
    db.delete(customer)
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="CUSTOMER_DELETED",
            resource=f"Customer #{customer_id} ({company})",
            details="Removed customer profile",
        )
    )
    db.commit()
    return {"message": "Customer deleted successfully", "id": customer_id}
