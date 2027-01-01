"""
Alerting & Incident Management Engine with Fingerprint Deduplication.
Prevents alert storms by grouping duplicate open alerts on (organization_id, fingerprint).
"""
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from ...models import ApplicationAlert, IncidentRecord


def raise_or_deduplicate_alert(
    db: Session,
    org_id: int,
    category: str,
    title: str,
    message: str,
    severity: str = "warning",
    service: str = "backend-api",
    trace_id: str = "",
    fingerprint: Optional[str] = None,
) -> Dict[str, Any]:
    fp = (fingerprint or f"{category}:{service}:{title[:60]}").lower().strip()
    existing = (
        db.query(ApplicationAlert)
        .filter(
            ApplicationAlert.organization_id == org_id,
            ApplicationAlert.fingerprint == fp,
            ApplicationAlert.status.in_(["open", "acknowledged"]),
        )
        .first()
    )
    if existing:
        existing.occurrence_count += 1
        existing.message = message
        if trace_id:
            existing.trace_id = trace_id
        db.flush()
        return {
            "id": existing.id,
            "deduplicated": True,
            "occurrence_count": existing.occurrence_count,
            "status": existing.status,
            "severity": existing.severity,
            "fingerprint": existing.fingerprint,
        }

    alert = ApplicationAlert(
        organization_id=org_id,
        fingerprint=fp,
        severity=severity,
        category=category,
        service=service,
        trace_id=trace_id,
        title=title[:220],
        message=message,
        status="open",
        occurrence_count=1,
    )
    db.add(alert)
    db.flush()

    if severity in ("high", "critical"):
        db.add(
            IncidentRecord(
                organization_id=org_id,
                alert_id=alert.id,
                title=title[:220],
                severity=severity,
                status="open",
                summary=message,
            )
        )
        db.flush()

    return {
        "id": alert.id,
        "deduplicated": False,
        "occurrence_count": 1,
        "status": alert.status,
        "severity": alert.severity,
        "fingerprint": alert.fingerprint,
    }


def acknowledge_alert(db: Session, alert: ApplicationAlert, actor_name: str) -> ApplicationAlert:
    alert.status = "acknowledged"
    alert.acknowledged_by = actor_name
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.flush()
    return alert


def resolve_alert(db: Session, alert: ApplicationAlert, actor_name: str, notes: str) -> ApplicationAlert:
    now = datetime.now(timezone.utc)
    alert.status = "resolved"
    alert.resolution_notes = notes.strip() or f"Resolved by {actor_name}"
    alert.resolved_at = now
    db.query(IncidentRecord).filter(
        IncidentRecord.alert_id == alert.id,
        IncidentRecord.organization_id == alert.organization_id,
    ).update({"status": "resolved", "root_cause": alert.resolution_notes, "resolved_at": now})
    db.flush()
    return alert
