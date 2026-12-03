"""Audit logging service for recording and querying read-only audit entries."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    user_id: int,
    action: str,
    event_type: str,
    result: str,
    details: str | None = None,
    commit: bool = True,
) -> AuditLog:
    """Append an audit log entry to the database."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        event_type=event_type,
        result=result,
        details=details,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    else:
        db.flush()
    return entry


def list_audit_logs(
    db: Session,
    *,
    user_id: int,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[AuditLog], int]:
    """Return audit logs for a user ordered newest-first, along with total count."""
    base_filter = AuditLog.user_id == user_id
    total = db.scalar(select(func.count(AuditLog.id)).where(base_filter)) or 0
    items = list(
        db.scalars(
            select(AuditLog)
            .where(base_filter)
            .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total
