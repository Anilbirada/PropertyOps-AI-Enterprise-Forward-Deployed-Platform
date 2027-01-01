from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ...core.security import require_permissions
from ...database.session import get_db
from ...models import Customer, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import CustomerCreate, CustomerOut, CustomerUpdate
from ...services.audit_service import record_user_audit
from ...utils.pagination import paginate_query

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("")
def list_customers(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    segment: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers.view")),
):
    repo = TenantRepository(db, Customer, current_user.organization_id)
    q = repo.base_query()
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

    result = paginate_query(q.order_by(Customer.created_at.desc()), page, page_size)
    result["items"] = [CustomerOut.model_validate(c) for c in result["items"]]
    return result


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers.view")),
):
    repo = TenantRepository(db, Customer, current_user.organization_id)
    customer = repo.get_by_id(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return CustomerOut.model_validate(customer)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers.manage")),
):
    repo = TenantRepository(db, Customer, current_user.organization_id)
    if repo.base_query().filter(Customer.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Customer with this email already exists in your organization")

    data = payload.model_dump()
    data["email"] = data["email"].lower()
    customer = Customer(organization_id=current_user.organization_id, **data)
    db.add(customer)
    db.flush()
    record_user_audit(
        db,
        current_user,
        action="CUSTOMER_CREATED",
        resource=f"Customer #{customer.id} ({customer.company})",
        details=f"Added {customer.name} ({customer.tier})",
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers.manage")),
):
    repo = TenantRepository(db, Customer, current_user.organization_id)
    customer = repo.get_by_id(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    updates = payload.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"]:
        updates["email"] = updates["email"].lower()
    for k, v in updates.items():
        setattr(customer, k, v)

    record_user_audit(
        db,
        current_user,
        action="CUSTOMER_UPDATED",
        resource=f"Customer #{customer.id} ({customer.company})",
        details=f"Updated: {', '.join(updates.keys())}",
    )
    db.commit()
    db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("customers.manage")),
):
    repo = TenantRepository(db, Customer, current_user.organization_id)
    customer = repo.get_by_id(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    company = customer.company
    repo.delete(customer)
    record_user_audit(
        db,
        current_user,
        action="CUSTOMER_DELETED",
        resource=f"Customer #{customer_id} ({company})",
        details="Deleted enterprise customer record",
    )
    db.commit()
    return {"message": "Customer deleted successfully", "id": customer_id}
