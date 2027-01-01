import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from argon2 import PasswordHasher, Type as Argon2Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..database.session import get_db
from ..models import (
    OrganizationRolePermission,
    Permission,
    RevokedToken,
    Role,
    RolePermission,
    User,
    UserSession,
)
from .config import get_settings

settings = get_settings()
security = HTTPBearer(auto_error=False)

# Argon2id enterprise password hasher (OWASP recommended parameters)
_argon2_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Argon2Type.ID,
)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    """Hashes a password using Argon2id."""
    return _argon2_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies Argon2id hashes (with seamless legacy PBKDF2-SHA256 verification)."""
    if stored_hash.startswith("$argon2"):
        try:
            return _argon2_hasher.verify(stored_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            return False
    # Legacy PBKDF2 fallback
    try:
        algo, salt_b64, dk_b64 = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def needs_password_rehash(stored_hash: str) -> bool:
    if not stored_hash.startswith("$argon2id$"):
        return True
    try:
        return _argon2_hasher.check_needs_rehash(stored_hash)
    except Exception:
        return True


def hash_token_value(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _create_jwt(payload_data: dict, secret: str) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(json.dumps(payload_data).encode("utf-8"))
    signing_input = f"{header}.{payload}".encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def _decode_jwt(token: str, secret: str) -> Optional[dict]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
        expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def create_access_token(
    user: User,
    session_id: Optional[str] = None,
    expires_seconds: Optional[int] = None,
) -> str:
    now = int(time.time())
    ttl = expires_seconds if expires_seconds is not None else settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    return _create_jwt(
        {
            "sub": str(user.id),
            "org_id": user.organization_id,
            "email": user.email,
            "role": user.role,
            "sid": session_id or "",
            "type": "access",
            "jti": str(uuid.uuid4()),
            "iat": now,
            "exp": now + ttl,
        },
        settings.JWT_SECRET_KEY,
    )


def create_refresh_token(user: User, session_id: Optional[str] = None) -> tuple[str, str, datetime]:
    now = int(time.time())
    jti = str(uuid.uuid4())
    exp_ts = now + settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    token = _create_jwt(
        {
            "sub": str(user.id),
            "org_id": user.organization_id,
            "email": user.email,
            "role": user.role,
            "sid": session_id or "",
            "type": "refresh",
            "jti": jti,
            "iat": now,
            "exp": exp_ts,
        },
        settings.JWT_REFRESH_SECRET_KEY,
    )
    return token, jti, datetime.fromtimestamp(exp_ts, tz=timezone.utc)


def decode_access_token(token: str) -> Optional[dict]:
    payload = _decode_jwt(token, settings.JWT_SECRET_KEY)
    if not payload or payload.get("type") != "access":
        return None
    return payload


def decode_refresh_token(token: str) -> Optional[dict]:
    payload = _decode_jwt(token, settings.JWT_REFRESH_SECRET_KEY)
    if not payload or payload.get("type") != "refresh":
        return None
    return payload


def is_token_revoked(db: Session, jti: str) -> bool:
    if not jti:
        return False
    return db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first() is not None


def revoke_token_payload(db: Session, payload: dict) -> None:
    jti = payload.get("jti")
    if not jti or is_token_revoked(db, jti):
        return
    exp_ts = payload.get("exp", int(time.time()) + 3600)
    db.add(
        RevokedToken(
            jti=jti,
            token_type=payload.get("type", "access"),
            user_id=int(payload["sub"]),
            expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
        )
    )


def set_pg_tenant_context(db: Session, organization_id: int) -> None:
    """Sets PostgreSQL session variable for Row-Level Security policies when connected to Postgres."""
    try:
        if db.bind and db.bind.dialect.name == "postgresql":
            db.execute(
                text("SELECT set_config('app.current_organization_id', :org_id, true)"),
                {"org_id": str(organization_id)},
            )
    except Exception:
        pass


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if is_token_revoked(db, payload.get("jti", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check if the parent session has been remotely revoked or expired
    sid = payload.get("sid")
    if sid:
        session_obj = db.query(UserSession).filter(UserSession.session_id == sid).first()
        if session_obj:
            now = datetime.now(timezone.utc)
            exp = session_obj.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if session_obj.is_revoked or exp < now:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session has expired or been revoked.",
                    headers={"WWW-Authenticate": "Bearer"},
                )

    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your organization administrator.",
        )

    set_pg_tenant_context(db, user.organization_id)
    return user


def get_user_permissions(db: Session, user: User) -> list[str]:
    """Resolves effective permissions for user = Role Base Permissions + Org-Specific Overrides."""
    if user.role == "platform_super_admin":
        all_perms = [p[0] for p in db.query(Permission.code).order_by(Permission.code.asc()).all()]
        return sorted(set(all_perms + ["platform.manage", "*"]))

    # Map legacy alias 'admin' -> 'org_admin' if needed
    lookup_role = "org_admin" if user.role == "admin" else user.role
    role_obj = db.query(Role).filter(Role.name == lookup_role).first()
    if not role_obj:
        role_obj = db.query(Role).filter(Role.name == user.role).first()
    if not role_obj:
        return []

    base_rows = (
        db.query(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id == role_obj.id)
        .all()
    )
    effective = {r[0] for r in base_rows}

    # Apply organization-specific overrides
    overrides = (
        db.query(Permission.code, OrganizationRolePermission.granted)
        .join(OrganizationRolePermission, OrganizationRolePermission.permission_id == Permission.id)
        .filter(
            OrganizationRolePermission.organization_id == user.organization_id,
            OrganizationRolePermission.role_id == role_obj.id,
        )
        .all()
    )
    for code, granted in overrides:
        if granted:
            effective.add(code)
        else:
            effective.discard(code)

    return sorted(effective)


def require_roles(*allowed_roles: str):
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role == "platform_super_admin":
            return current_user
        normalized = "org_admin" if current_user.role == "admin" else current_user.role
        if current_user.role not in allowed_roles and normalized not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role: {', '.join(allowed_roles)}",
            )
        return current_user

    return _checker


def require_permissions(*required_codes: str):
    def _checker(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        perms = set(get_user_permissions(db, current_user))
        if "*" in perms:
            return current_user
        missing = [c for c in required_codes if c not in perms]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Missing: {', '.join(missing)}",
            )
        return current_user

    return _checker
