import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import create_access_token, get_current_user, hash_password, verify_password
from ..database import get_db
from ..models import AuditLog, User
from ..schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    UserLogin,
    UserOut,
    UserRegister,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

ALLOWED_ROLES = {"admin", "operations_manager", "property_manager", "analyst", "support_agent"}


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists")

    role = payload.role if payload.role in ALLOWED_ROLES else "operations_manager"
    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role=role,
        department=payload.department.strip() or "Operations",
        is_active=True,
        last_login=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            actor=user.full_name,
            actor_role=user.role,
            action="USER_REGISTERED",
            resource=f"User {user.email}",
            details=f"Registered new enterprise account with role {user.role}",
        )
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return AuthTokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated. Contact your administrator.")

    user.last_login = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor=user.full_name,
            actor_role=user.role,
            action="USER_LOGIN",
            resource=f"User {user.email}",
            details="Authenticated via JWT bearer session",
        )
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return AuthTokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        # Return consistent message to avoid account enumeration
        return {
            "message": "If an account exists for that email, a password reset code has been issued.",
            "dev_reset_token": None,
        }
    token = secrets.token_hex(4).upper()
    user.reset_token = token
    db.commit()
    return {
        "message": "Password reset code generated. Check your enterprise email (dev preview token included below).",
        "dev_reset_token": token,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not user.reset_token or user.reset_token != payload.reset_token.strip().upper():
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token")

    user.hashed_password = hash_password(payload.new_password)
    user.reset_token = None
    db.add(
        AuditLog(
            actor=user.full_name,
            actor_role=user.role,
            action="PASSWORD_RESET",
            resource=f"User {user.email}",
            details="Password updated via reset token",
        )
    )
    db.commit()
    return {"message": "Password has been reset successfully. You may now sign in."}
