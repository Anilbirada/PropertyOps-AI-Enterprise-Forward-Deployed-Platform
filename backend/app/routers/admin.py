from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..auth import get_current_user, hash_password
from ..database import get_db
from ..models import AuditLog, OrganizationSettings, User
from ..schemas import AdminUserCreate, AdminUserUpdate, OrgSettingsUpdate, UserOut

router = APIRouter(prefix="/admin", tags=["Admin Settings"])

ROLE_PERMISSIONS = [
    {
        "role": "admin",
        "label": "Platform Administrator",
        "description": "Full platform governance, RBAC administration, security settings, and audit log access.",
        "permissions": ["all_modules", "manage_users", "approve_all", "manage_integrations", "security_settings"],
    },
    {
        "role": "operations_manager",
        "label": "Operations Manager",
        "description": "Portfolio oversight, workflow automation, maintenance approvals, and AI agent execution.",
        "permissions": ["dashboard", "customers", "properties", "maintenance", "workflows", "approvals", "ai_agents"],
    },
    {
        "role": "property_manager",
        "label": "Property Manager",
        "description": "Day-to-day property management, tenant support, knowledge base uploads, and ticket dispatch.",
        "permissions": ["dashboard", "properties", "maintenance", "knowledge_base", "ai_assistant"],
    },
    {
        "role": "analyst",
        "label": "AI & Business Analyst",
        "description": "Executive analytics, report exports, RAG knowledge curation, and agent performance monitoring.",
        "permissions": ["dashboard", "analytics", "knowledge_base", "ai_assistant", "ai_agents"],
    },
    {
        "role": "support_agent",
        "label": "Support Specialist",
        "description": "Ticket triage, customer communication, and AI Assistant human escalation handling.",
        "permissions": ["dashboard", "maintenance", "ai_assistant", "customers_read"],
    },
]


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        department=payload.department,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="ADMIN_USER_CREATED",
            resource=f"User {user.email}",
            details=f"Provisioned {user.role} in {user.department}",
        )
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(user, k, v)
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="ADMIN_USER_UPDATED",
            resource=f"User {user.email}",
            details=f"Updated: {', '.join(updates.keys())}",
        )
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/roles")
def get_roles(current_user: User = Depends(get_current_user)):
    return ROLE_PERMISSIONS


@router.get("/organization")
def get_org_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org = db.query(OrganizationSettings).first()
    if not org:
        org = OrganizationSettings()
        db.add(org)
        db.commit()
        db.refresh(org)
    return {
        "id": org.id,
        "org_name": org.org_name,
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
    current_user: User = Depends(get_current_user),
):
    org = db.query(OrganizationSettings).first()
    if not org:
        org = OrganizationSettings()
        db.add(org)
        db.flush()
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(org, k, v)
    db.add(
        AuditLog(
            actor=current_user.full_name,
            actor_role=current_user.role,
            action="ORG_SETTINGS_UPDATED",
            resource=org.org_name,
            details=f"Modified settings: {', '.join(updates.keys())}",
        )
    )
    db.commit()
    db.refresh(org)
    return {"message": "Organization and security settings saved", "org_name": org.org_name}


@router.get("/audit-logs")
def get_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total = db.query(AuditLog).count()
    logs = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "items": [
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
            for l in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }
