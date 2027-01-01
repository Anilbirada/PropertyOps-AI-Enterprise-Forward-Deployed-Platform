import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    get_current_user,
    get_user_permissions,
    hash_password,
    hash_token_value,
    is_token_revoked,
    needs_password_rehash,
    revoke_token_payload,
    verify_password,
)
from ...database.seed import ensure_rbac_catalog, seed_default_agents_for_org
from ...database.session import get_db
from ...models import LoginHistory, Organization, Role, User, UserSession
from ...schemas.v1 import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LogoutRequest,
    ProfileUpdateRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    UserLogin,
    UserOut,
    UserRegister,
)
from ...services.audit_service import record_audit

router = APIRouter(prefix="/auth", tags=["Authentication & Sessions"])
bearer_scheme = HTTPBearer(auto_error=False)
settings = get_settings()

ALLOWED_SELF_REGISTER_ROLES = {
    "org_admin",
    "property_manager",
    "support_agent",
    "customer",
}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or f"org-{secrets.token_hex(3)}"


def _serialize_user(db: Session, user: User) -> UserOut:
    out = UserOut.model_validate(user)
    out.permissions = get_user_permissions(db, user)
    return out


def _set_auth_cookies(response: Response, refresh_token: str) -> None:
    csrf_token = secrets.token_urlsafe(24)
    response.set_cookie(
        key="propertyops_refresh",
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key="propertyops_csrf",
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key="propertyops_refresh", path="/api/v1/auth")
    response.delete_cookie(key="propertyops_csrf", path="/")


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegister,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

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

    # Normalize legacy role names if supplied by older clients
    raw_role = payload.role.strip().lower()
    if raw_role == "admin":
        raw_role = "org_admin"
    elif raw_role == "operations_manager":
        raw_role = "org_admin"
    elif raw_role == "analyst":
        raw_role = "property_manager"

    # Never allow self-registration as platform_super_admin
    role_name = raw_role if raw_role in ALLOWED_SELF_REGISTER_ROLES else "customer"
    role_obj = db.query(Role).filter(Role.name == role_name).first()

    now = datetime.now(timezone.utc)
    user = User(
        organization_id=org.id,
        role_id=role_obj.id if role_obj else None,
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role=role_name,
        department=payload.department.strip() or "Operations",
        is_active=True,
        last_login=now,
    )
    db.add(user)
    db.flush()

    session_id = str(uuid.uuid4())
    access_token = create_access_token(user, session_id=session_id)
    refresh_token, refresh_jti, refresh_exp = create_refresh_token(user, session_id=session_id)

    client_ip = request.client.host if request.client else "127.0.0.1"
    user_agent = (request.headers.get("user-agent") or "")[:290]

    db.add(
        UserSession(
            session_id=session_id,
            organization_id=org.id,
            user_id=user.id,
            refresh_jti=refresh_jti,
            ip_address=client_ip,
            user_agent=user_agent,
            expires_at=refresh_exp,
            last_active_at=now,
        )
    )
    db.add(
        LoginHistory(
            organization_id=org.id,
            user_id=user.id,
            email=user.email,
            ip_address=client_ip,
            user_agent=user_agent,
            success=True,
            failure_reason="",
        )
    )
    record_audit(
        db,
        organization_id=org.id,
        actor=user.full_name,
        actor_role=user.role,
        action="USER_REGISTERED",
        resource=f"User {user.email}",
        details=f"Registered in org '{org.name}' with role '{user.role}' (Argon2id)",
        ip_address=client_ip,
    )
    db.commit()
    db.refresh(user)

    _set_auth_cookies(response, refresh_token)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        session_id=session_id,
        user=_serialize_user(db, user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    email = payload.email.lower()
    client_ip = request.client.host if request.client else "127.0.0.1"
    user_agent = (request.headers.get("user-agent") or "")[:290]
    now = datetime.now(timezone.utc)

    user = db.query(User).filter(User.email == email).first()
    if not user:
        db.add(
            LoginHistory(
                organization_id=None,
                user_id=None,
                email=email,
                ip_address=client_ip,
                user_agent=user_agent,
                success=False,
                failure_reason="account_not_found",
            )
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_active:
        db.add(
            LoginHistory(
                organization_id=user.organization_id,
                user_id=user.id,
                email=email,
                ip_address=client_ip,
                user_agent=user_agent,
                success=False,
                failure_reason="account_disabled",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=403,
            detail="Account is deactivated. Contact your organization administrator.",
        )

    # Brute-force lockout check
    if user.locked_until:
        locked_until = user.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            db.add(
                LoginHistory(
                    organization_id=user.organization_id,
                    user_id=user.id,
                    email=email,
                    ip_address=client_ip,
                    user_agent=user_agent,
                    success=False,
                    failure_reason="account_locked_brute_force",
                )
            )
            db.commit()
            raise HTTPException(
                status_code=423,
                detail="Account temporarily locked due to repeated failed login attempts. Try again later.",
            )
        else:
            user.locked_until = None
            user.failed_login_attempts = 0

    if not verify_password(payload.password, user.hashed_password):
        user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
        reason = "invalid_password"
        if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOCKOUT_DURATION_MINUTES)
            reason = "invalid_password_lockout_triggered"
        db.add(
            LoginHistory(
                organization_id=user.organization_id,
                user_id=user.id,
                email=email,
                ip_address=client_ip,
                user_agent=user_agent,
                success=False,
                failure_reason=reason,
            )
        )
        record_audit(
            db,
            organization_id=user.organization_id,
            actor=user.full_name,
            actor_role=user.role,
            action="LOGIN_FAILED",
            resource=f"User {user.email}",
            details=f"Failed attempt #{user.failed_login_attempts} ({reason})",
            ip_address=client_ip,
            status="failed",
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # Successful login: reset lockout counters & transparently upgrade legacy hash to Argon2id
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login = now
    if needs_password_rehash(user.hashed_password):
        user.hashed_password = hash_password(payload.password)

    session_id = str(uuid.uuid4())
    access_token = create_access_token(user, session_id=session_id)
    refresh_token, refresh_jti, refresh_exp = create_refresh_token(user, session_id=session_id)

    db.add(
        UserSession(
            session_id=session_id,
            organization_id=user.organization_id,
            user_id=user.id,
            refresh_jti=refresh_jti,
            ip_address=client_ip,
            user_agent=user_agent,
            expires_at=refresh_exp,
            last_active_at=now,
        )
    )
    db.add(
        LoginHistory(
            organization_id=user.organization_id,
            user_id=user.id,
            email=email,
            ip_address=client_ip,
            user_agent=user_agent,
            success=True,
            failure_reason="",
        )
    )
    record_audit(
        db,
        organization_id=user.organization_id,
        actor=user.full_name,
        actor_role=user.role,
        action="USER_LOGIN",
        resource=f"User {user.email}",
        details=f"Authenticated session {session_id[:8]}",
        ip_address=client_ip,
    )
    db.commit()
    db.refresh(user)

    _set_auth_cookies(response, refresh_token)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        session_id=session_id,
        user=_serialize_user(db, user),
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_tokens(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = None,
    propertyops_refresh: str | None = Cookie(default=None),
    propertyops_csrf: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    raw_refresh = payload.refresh_token if payload and payload.refresh_token else None
    if not raw_refresh and propertyops_refresh:
        # Enforce CSRF double-submit check when authenticating via HttpOnly cookie
        csrf_header = request.headers.get("X-CSRF-Token")
        if not propertyops_csrf or not csrf_header or csrf_header != propertyops_csrf:
            raise HTTPException(status_code=403, detail="CSRF token validation failed")
        raw_refresh = propertyops_refresh

    if not raw_refresh:
        raise HTTPException(status_code=401, detail="Refresh token required")

    decoded = decode_refresh_token(raw_refresh)
    if not decoded:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    if is_token_revoked(db, decoded.get("jti", "")):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    user = db.query(User).filter(User.id == int(decoded["sub"])).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive or not found")

    sid = decoded.get("sid") or str(uuid.uuid4())
    session_obj = db.query(UserSession).filter(UserSession.session_id == sid).first()
    if session_obj and session_obj.is_revoked:
        raise HTTPException(status_code=401, detail="Session has been revoked")

    # Rotate refresh token and revoke old JTI
    revoke_token_payload(db, decoded)
    new_access = create_access_token(user, session_id=sid)
    new_refresh, new_jti, new_exp = create_refresh_token(user, session_id=sid)

    now = datetime.now(timezone.utc)
    if session_obj:
        session_obj.refresh_jti = new_jti
        session_obj.expires_at = new_exp
        session_obj.last_active_at = now
    db.commit()

    _set_auth_cookies(response, new_refresh)
    return AuthTokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        session_id=sid,
        user=_serialize_user(db, user),
    )


@router.post("/logout")
def logout(
    response: Response,
    payload: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sid = None
    if credentials and credentials.credentials:
        access_payload = decode_access_token(credentials.credentials)
        if access_payload:
            sid = access_payload.get("sid")
            revoke_token_payload(db, access_payload)
    if payload and payload.refresh_token:
        refresh_payload = decode_refresh_token(payload.refresh_token)
        if refresh_payload:
            sid = sid or refresh_payload.get("sid")
            revoke_token_payload(db, refresh_payload)
    if sid:
        sess = db.query(UserSession).filter(UserSession.session_id == sid).first()
        if sess:
            sess.is_revoked = True

    record_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user.full_name,
        actor_role=current_user.role,
        action="USER_LOGOUT",
        resource=f"User {current_user.email}",
        details="Revoked active session and tokens",
    )
    db.commit()
    _clear_auth_cookies(response)
    return {"message": "Signed out and revoked session tokens successfully"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(db, current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(current_user, k, v)
    record_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user.full_name,
        actor_role=current_user.role,
        action="PROFILE_UPDATED",
        resource=f"User {current_user.email}",
        details=f"Updated profile fields: {', '.join(updates.keys())}",
    )
    db.commit()
    db.refresh(current_user)
    return _serialize_user(db, current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.hashed_password = hash_password(payload.new_password)
    record_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user.full_name,
        actor_role=current_user.role,
        action="PASSWORD_CHANGED",
        resource=f"User {current_user.email}",
        details="Password updated via authenticated account settings",
    )
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/sessions")
def list_my_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(UserSession)
        .filter(
            UserSession.organization_id == current_user.organization_id,
            UserSession.user_id == current_user.id,
        )
        .order_by(UserSession.last_active_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": s.id,
            "session_id": s.session_id,
            "ip_address": s.ip_address,
            "user_agent": s.user_agent,
            "is_revoked": s.is_revoked,
            "expires_at": s.expires_at.isoformat(),
            "last_active_at": s.last_active_at.isoformat(),
            "created_at": s.created_at.isoformat(),
        }
        for s in sessions
    ]


@router.delete("/sessions/{session_id}")
def revoke_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = (
        db.query(UserSession)
        .filter(
            UserSession.session_id == session_id,
            UserSession.user_id == current_user.id,
            UserSession.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    sess.is_revoked = True
    record_audit(
        db,
        organization_id=current_user.organization_id,
        actor=current_user.full_name,
        actor_role=current_user.role,
        action="SESSION_REVOKED",
        resource=f"Session {session_id[:8]}",
        details="User remotely revoked active session",
    )
    db.commit()
    return {"message": "Session revoked successfully", "session_id": session_id}


@router.get("/login-history")
def list_login_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    entries = (
        db.query(LoginHistory)
        .filter(LoginHistory.user_id == current_user.id)
        .order_by(LoginHistory.created_at.desc())
        .limit(25)
        .all()
    )
    return [
        {
            "id": e.id,
            "email": e.email,
            "ip_address": e.ip_address,
            "user_agent": e.user_agent,
            "success": e.success,
            "failure_reason": e.failure_reason,
            "created_at": e.created_at.isoformat(),
        }
        for e in entries
    ]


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
    user.failed_login_attempts = 0
    user.locked_until = None
    record_audit(
        db,
        organization_id=user.organization_id,
        actor=user.full_name,
        actor_role=user.role,
        action="PASSWORD_RESET",
        resource=f"User {user.email}",
        details="Password securely reset with Argon2id",
    )
    db.commit()
    return {"message": "Password has been reset successfully. You may now sign in."}
