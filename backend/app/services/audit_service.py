from sqlalchemy.orm import Session

from ..models import AuditLog, Notification, User


def record_audit(
    db: Session,
    organization_id: int,
    actor: str,
    actor_role: str,
    action: str,
    resource: str,
    details: str = "",
    ip_address: str = "127.0.0.1",
    status: str = "success",
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        actor=actor,
        actor_role=actor_role,
        action=action,
        resource=resource,
        details=details,
        ip_address=ip_address,
        status=status,
    )
    db.add(entry)
    return entry


def record_user_audit(
    db: Session,
    user: User,
    action: str,
    resource: str,
    details: str = "",
    ip_address: str = "127.0.0.1",
) -> AuditLog:
    return record_audit(
        db=db,
        organization_id=user.organization_id,
        actor=user.full_name,
        actor_role=user.role,
        action=action,
        resource=resource,
        details=details,
        ip_address=ip_address,
    )


def create_notification(
    db: Session,
    organization_id: int,
    title: str,
    message: str,
    severity: str = "info",
    user_id: int | None = None,
    link_path: str = "",
) -> Notification:
    notif = Notification(
        organization_id=organization_id,
        user_id=user_id,
        title=title,
        message=message,
        severity=severity,
        link_path=link_path,
    )
    db.add(notif)
    return notif
