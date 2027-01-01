from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from ..database.base import Base, TimestampMixin


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("session_timeout_mins >= 15 AND session_timeout_mins <= 1440", name="ck_org_session_timeout"),
        CheckConstraint("ai_auto_approve_threshold >= 0", name="ck_org_ai_threshold"),
        CheckConstraint("data_retention_days >= 30", name="ck_org_retention_days"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    domain = Column(String(150), default="propertyops.ai", nullable=False)
    timezone = Column(String(80), default="America/New_York", nullable=False)
    support_email = Column(String(200), default="enterprise-ops@propertyops.ai", nullable=False)
    sso_enabled = Column(Boolean, default=True, nullable=False)
    mfa_required = Column(Boolean, default=True, nullable=False)
    session_timeout_mins = Column(Integer, default=480, nullable=False)
    ai_auto_approve_threshold = Column(Float, default=2500.0, nullable=False)
    data_retention_days = Column(Integer, default=365, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")


class Role(Base, TimestampMixin):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(60), unique=True, index=True, nullable=False)
    label = Column(String(120), nullable=False)
    description = Column(String(300), default="", nullable=False)

    role_permissions = relationship("RolePermission", back_populates="role", cascade="all, delete-orphan")


class Permission(Base, TimestampMixin):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(100), unique=True, index=True, nullable=False)
    resource = Column(String(60), nullable=False)
    action = Column(String(60), nullable=False)
    description = Column(String(255), default="", nullable=False)

    role_permissions = relationship("RolePermission", back_populates="permission", cascade="all, delete-orphan")


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )

    id = Column(Integer, primary_key=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True)

    role = relationship("Role", back_populates="role_permissions")
    permission = relationship("Permission", back_populates="role_permissions")


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_org_role", "organization_id", "role"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="SET NULL"), nullable=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(60), default="operations_manager", nullable=False)
    department = Column(String(100), default="Operations", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    mfa_enabled = Column(Boolean, default=False, nullable=False)
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    reset_token_hash = Column(String(128), nullable=True)
    reset_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)

    organization = relationship("Organization", back_populates="users")
    role_obj = relationship("Role")


class RevokedToken(Base, TimestampMixin):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, index=True)
    jti = Column(String(120), unique=True, index=True, nullable=False)
    token_type = Column(String(20), nullable=False)  # access, refresh
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)


class OrganizationRolePermission(Base, TimestampMixin):
    """Organization-specific permission overrides for a role (grant or revoke)."""
    __tablename__ = "organization_role_permissions"
    __table_args__ = (
        UniqueConstraint("organization_id", "role_id", "permission_id", name="uq_org_role_perm"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False, index=True)
    granted = Column(Boolean, default=True, nullable=False)


class UserSession(Base, TimestampMixin):
    """Active and revoked user authentication sessions for refresh rotation & session management."""
    __tablename__ = "user_sessions"
    __table_args__ = (
        Index("ix_sessions_org_user", "organization_id", "user_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), unique=True, index=True, nullable=False)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    refresh_jti = Column(String(120), index=True, nullable=False)
    ip_address = Column(String(60), default="127.0.0.1", nullable=False)
    user_agent = Column(String(300), default="", nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    last_active_at = Column(DateTime(timezone=True), nullable=False)


class LoginHistory(Base, TimestampMixin):
    """Immutable log of successful and failed login attempts for security monitoring."""
    __tablename__ = "login_history"
    __table_args__ = (
        Index("ix_login_history_org_user", "organization_id", "user_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    email = Column(String(200), index=True, nullable=False)
    ip_address = Column(String(60), default="127.0.0.1", nullable=False)
    user_agent = Column(String(300), default="", nullable=False)
    success = Column(Boolean, default=False, nullable=False)
    failure_reason = Column(String(200), default="", nullable=False)
