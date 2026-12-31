from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...core.security import hash_password, require_permissions
from ...database.session import get_db
from ...models import AuditLog, Organization, Role, User
from ...repositories.tenant_repo import TenantRepository
from ...schemas.v1 import AdminUserCreate, AdminUserUpdate, OrgSettingsUpdate, UserOut
from ...services.audit_service import record_user_audit
from ...utils.pagination import paginate_query

router = APIRouter(prefix="/admin", tags=["Admin Settings"])


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    repo = TenantRepository(db, User, current_user.organization_id)
    users = repo.base_query().order_by(User.created_at.desc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    role_obj = db.query(Role).filter(Role.name == payload.role).first()
    user = User(
        organization_id=current_user.organization_id,
        role_id=role_obj.id if role_obj else None,
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        department=payload.department,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_user_audit(
        db,
        current_user,
        action="ADMIN_USER_CREATED",
        resource=f"User {user.email}",
        details=f"Provisioned {user.role} in {user.department}",
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    repo = TenantRepository(db, User, current_user.organization_id)
    user = repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found in organization")
    updates = payload.model_dump(exclude_unset=True)
    if "role" in updates:
        role_obj = db.query(Role).filter(Role.name == updates["role"]).first()
        user.role_id = role_obj.id if role_obj else None
    for k, v in updates.items():
        setattr(user, k, v)
    record_user_audit(
        db,
        current_user,
        action="ADMIN_USER_UPDATED",
        resource=f"User {user.email}",
        details=f"Updated: {', '.join(updates.keys())}",
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/roles")
def get_roles(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    roles = db.query(Role).order_by(Role.id.asc()).all()
    return [
        {
            "role": r.name,
            "label": r.label,
            "description": r.description,
            "permissions": [rp.permission.code for rp in r.role_permissions if rp.permission],
        }
        for r in roles
    ]


@router.get("/organization")
def get_org_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return {
        "id": org.id,
        "org_name": org.name,
        "domain": org.domain,
        "timezone": org.timezone,
        "support_email": org.support_email,
        "sso_enabled": org.sso_enabled,
        "mfa_required": org.mfa_required,
        "session_timeout_mins": org.session_timeout_mins,
        "ai_auto_approve_threshold": org.ai_auto_approve_threshold,
        "data_retention_days": org.data_retention_days,
    }


@router.put("/organization")
def update_org_settings(
    payload: OrgSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    updates = payload.model_dump(exclude_unset=True)
    if "org_name" in updates:
        org.name = updates.pop("org_name")
    for k, v in updates.items():
        setattr(org, k, v)
    record_user_audit(
        db,
        current_user,
        action="ORG_SETTINGS_UPDATED",
        resource=org.name,
        details=f"Modified organization & security settings",
    )
    db.commit()
    db.refresh(org)
    return {"message": "Organization and security settings saved", "org_name": org.name}


@router.get("/audit-logs")
def get_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions("admin:manage")),
):
    repo = TenantRepository(db, AuditLog, current_user.organization_id)
    result = paginate_query(repo.base_query().order_by(AuditLog.created_at.desc()), page, page_size)
    result["items"] = [
        {
            "id": l.id,
            "actor": l.actor,
            "actor_role": l.actor_role,
            "action": l.action,
            "resource": l.resource,
            "details": l.details,
            "ip_address": l.ip_address,
            "status": l.status,
            "created_at": l.created_at.isoformat(),
        }
        for l in result["items"]
    ]
    return result
