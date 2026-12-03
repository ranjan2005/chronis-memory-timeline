"""Privacy permission service enforcing fail-closed category access checks."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Permission, User, utc_now
from app.schemas import EventType
from app.services.audit import record_audit_log


class UserNotFoundError(Exception):
    """Raised when the referenced user does not exist."""


def get_user_permissions(db: Session, *, user_id: int) -> list[Permission]:
    """Return all category permissions for a user in canonical category order."""
    if db.get(User, user_id) is None:
        raise UserNotFoundError(f"User {user_id} was not found.")

    rows = list(db.scalars(select(Permission).where(Permission.user_id == user_id)).all())
    order_map = {event_type.value: idx for idx, event_type in enumerate(EventType)}
    rows.sort(key=lambda row: order_map.get(row.event_type, len(order_map)))
    return rows


def get_enabled_event_types(db: Session, *, user_id: int) -> set[str]:
    """Return the set of event types currently enabled for the user."""
    enabled = db.scalars(
        select(Permission.event_type).where(
            Permission.user_id == user_id,
            Permission.enabled.is_(True),
        )
    ).all()
    return set(enabled)


def is_event_type_enabled(db: Session, *, user_id: int, event_type: EventType | str) -> bool:
    """Check whether access to a specific category is enabled (fail-closed if missing)."""
    type_value = event_type.value if isinstance(event_type, EventType) else event_type
    enabled = db.scalar(
        select(Permission.enabled).where(
            Permission.user_id == user_id,
            Permission.event_type == type_value,
        )
    )
    return bool(enabled) if enabled is not None else False


def update_permission(
    db: Session,
    *,
    user_id: int,
    event_type: EventType,
    enabled: bool,
) -> Permission:
    """Toggle a category permission ON or OFF and record an audit entry."""
    if db.get(User, user_id) is None:
        raise UserNotFoundError(f"User {user_id} was not found.")

    permission = db.scalar(
        select(Permission).where(
            Permission.user_id == user_id,
            Permission.event_type == event_type.value,
        )
    )
    if permission is None:
        permission = Permission(
            user_id=user_id,
            event_type=event_type.value,
            enabled=enabled,
            updated_at=utc_now(),
        )
        db.add(permission)
    else:
        permission.enabled = enabled
        permission.updated_at = utc_now()

    state_label = "ENABLED" if enabled else "DISABLED"
    record_audit_log(
        db,
        user_id=user_id,
        action="PERMISSION_UPDATED",
        event_type=event_type.value,
        result=state_label,
        details=f"Privacy permission for '{event_type.value}' set to {'ON' if enabled else 'OFF'}.",
        commit=False,
    )
    db.commit()
    db.refresh(permission)
    return permission
