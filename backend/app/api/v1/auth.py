import re
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    get_current_user,
    hash_password,
    hash_token_value,
    is_token_revoked,
    revoke_token_payload,
    verify_password,
)
from ...database.seed import ensure_rbac_catalog, seed_default_agents_for_org
from ...database.session import get_db
from ...models import Organization, Role, User
from ...schemas.v1 import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LogoutRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    UserLogin,
    UserOut,
    UserRegister,
)
from ...services.audit_service import record_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)
settings = get_settings()

ALLOWED_SELF_REGISTER_ROLES = {"admin", "operations_manager", "property_manager", "analyst", "support_agent"}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or f"org-{secrets.token_hex(3)}"


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists")

    ensure_rbac_catalog(db)

    if payload.organization_name and payload.organization_name.strip():
        org_name = payload.organization_name.strip()
        slug = _slugify(org_name)
        if db.query(Organization).filter(Organization.slug == slug).first():
            slug = f"{slug}-{secrets.token_hex(2)}"
        org = Organization(name=org_name, slug=slug)
        db.add(org)
        db.flush()
        seed_default_agents_for_org(db, org.id, datetime.now(timezone.utc))
    else:
        org = db.query(Organization).order_by(Organization.id.asc()).first()
        if not org:
            org = Organization(name="PropertyOps Default Organization", slug="propertyops-default")
            db.add(org)
            db.flush()
            seed_default_agents_for_org(db, org.id, datetime.now(timezone.utc))

    role_name = payload.role if payload.role in ALLOWED_SELF_REGISTER_ROLES else "operations_manager"
    role_obj = db.query(Role).filter(Role.name == role_name).first()

    user = User(
        organization_id=org.id,
        role_id=role_obj.id if role_obj else None,
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role=role_name,
        department=payload.department.strip() or "Operations",
        is_active=True,
        last_login=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    client_ip = request.client.host if request.client else "127.0.0.1"
    record_audit(
        db,
        organization_id=org.id,
        actor=user.full_name,
        actor_role=user.role,
        action="USER_REGISTERED",
        resource=f"User {user.email}",
        details=f"Registered in org '{org.name}' with role '{user.role}'",
        ip_address=client_ip,
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated. Contact your administrator.")

    user.last_login = datetime.now(timezone.utc)
    client_ip = request.client.host if request.client else "127.0.0.1"
    record_audit(
        db,
        organization_id=user.organization_id,
        actor=user.full_name,
        actor_role=user.role,
        action="USER_LOGIN",
        resource=f"User {user.email}",
        details="Authenticated with JWT access + refresh session",
        ip_address=client_ip,
    )
    db.commit()
    db.refresh(user)

    return AuthTokenResponse(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    decoded = decode_refresh_token(payload.refresh_token)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    if is_token_revoked(db, decoded.get("jti", "")):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    user = db.query(User).filter(User.id == int(decoded["sub"])).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive or not found")

    # Rotate refresh token by revoking old one
    revoke_token_payload(db, decoded)
    db.commit()

    return AuthTokenResponse(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/logout")
def logout(
    payload: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials and credentials.credentials:
        access_payload = decode_access_token(credentials.credentials)
        if access_payload:
            revoke_token_payload(db, access_payload)
    if payload and payload.refresh_token:
        refresh_payload = decode_refresh_token(payload.refresh_token)
        if refresh_payload:
            revoke_token_payload(db, refresh_payload)

    record_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user.full_name,
        actor_role=current_user.role,
        action="USER_LOGOUT",
        resource=f"User {current_user.email}",
        details="Revoked active session tokens",
    )
    db.commit()
    return {"message": "Signed out and revoked session tokens successfully"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        return {
            "message": "If an account exists for that email, a password reset code has been issued.",
            "dev_reset_token": None,
        }
    raw_token = secrets.token_hex(4).upper()
    user.reset_token_hash = hash_token_value(raw_token)
    user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    db.commit()
    return {
        "message": "Password reset code generated.",
        "dev_reset_token": raw_token if settings.ENVIRONMENT != "production" else None,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    now = datetime.now(timezone.utc)
    if (
        not user
        or not user.reset_token_hash
        or not user.reset_token_expires_at
        or user.reset_token_hash != hash_token_value(payload.reset_token.strip().upper())
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token")

    exp = user.reset_token_expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=400, detail="Password reset token has expired")

    user.hashed_password = hash_password(payload.new_password)
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    record_audit(
        db,
        organization_id=user.organization_id,
        actor=user.full_name,
        actor_role=user.role,
        action="PASSWORD_RESET",
        resource=f"User {user.email}",
        details="Password securely reset",
    )
    db.commit()
    return {"message": "Password has been reset successfully. You may now sign in."}
