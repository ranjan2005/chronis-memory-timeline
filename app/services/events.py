"""Event service with backend-enforced category privacy checks and audit logging."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Event, User, utc_now
from app.schemas import EventCreate, EventType, SortOrder
from app.services.audit import record_audit_log
from app.services.permissions import (
    UserNotFoundError,
    get_enabled_event_types,
    is_event_type_enabled,
)


class EventNotFoundError(Exception):
    """Raised when an event does not exist for the target user."""


class CategoryPermissionDeniedError(Exception):
    """Raised when an API caller requests a category whose permission is OFF."""

    def __init__(self, event_type: str, user_id: int) -> None:
        self.event_type = event_type
        self.user_id = user_id
        super().__init__(
            f"Access denied: privacy permission for category '{event_type}' is turned OFF."
        )


def list_events(
    db: Session,
    *,
    user_id: int,
    event_type: EventType | None = None,
    limit: int = 20,
    offset: int = 0,
    order: SortOrder = SortOrder.ASC,
) -> tuple[list[Event], int]:
    """Query timeline events after enforcing category permissions in the backend."""
    if db.get(User, user_id) is None:
        raise UserNotFoundError(f"User {user_id} was not found.")

    if event_type is not None:
        if not is_event_type_enabled(db, user_id=user_id, event_type=event_type):
            record_audit_log(
                db,
                user_id=user_id,
                action="READ_EVENTS",
                event_type=event_type.value,
                result="DENIED",
                details=f"Blocked filtered query for disabled category '{event_type.value}'.",
            )
            raise CategoryPermissionDeniedError(event_type.value, user_id)

        filters = [Event.user_id == user_id, Event.type == event_type.value]
        audit_type = event_type.value
        audit_details = f"Returned filtered '{event_type.value}' events."
    else:
        enabled_types = get_enabled_event_types(db, user_id=user_id)
        if not enabled_types:
            record_audit_log(
                db,
                user_id=user_id,
                action="READ_EVENTS",
                event_type="all",
                result="DENIED",
                details="All categories are disabled; returned 0 events.",
            )
            return [], 0

        filters = [Event.user_id == user_id, Event.type.in_(sorted(enabled_types))]
        disabled_types = sorted(t.value for t in EventType if t.value not in enabled_types)
        audit_type = "all"
        if disabled_types:
            audit_details = (
                f"Returned permitted categories ({', '.join(sorted(enabled_types))}); "
                f"excluded disabled ({', '.join(disabled_types)})."
            )
        else:
            audit_details = "Returned all permitted categories."

    total = db.scalar(select(func.count(Event.id)).where(*filters)) or 0
    order_clauses = (
        (Event.timestamp.asc(), Event.id.asc())
        if order == SortOrder.ASC
        else (Event.timestamp.desc(), Event.id.desc())
    )
    items = list(
        db.scalars(
            select(Event)
            .where(*filters)
            .order_by(*order_clauses)
            .offset(offset)
            .limit(limit)
        ).all()
    )

    record_audit_log(
        db,
        user_id=user_id,
        action="READ_EVENTS",
        event_type=audit_type,
        result="ALLOWED",
        details=f"{audit_details} (count={len(items)}, total={total}).",
    )
    return items, total


def get_event_by_id(db: Session, *, user_id: int, event_id: int) -> Event:
    """Return a single event if it exists and its category permission is enabled."""
    event = db.scalar(
        select(Event).where(Event.id == event_id, Event.user_id == user_id)
    )
    if event is None:
        raise EventNotFoundError(f"Event {event_id} was not found.")

    if not is_event_type_enabled(db, user_id=user_id, event_type=event.type):
        record_audit_log(
            db,
            user_id=user_id,
            action="READ_EVENT",
            event_type=event.type,
            result="DENIED",
            details=f"Blocked direct access to event #{event_id} ('{event.type}' is OFF).",
        )
        raise CategoryPermissionDeniedError(event.type, user_id)

    record_audit_log(
        db,
        user_id=user_id,
        action="READ_EVENT",
        event_type=event.type,
        result="ALLOWED",
        details=f"Accessed event #{event_id}.",
    )
    return event


def create_event(db: Session, *, payload: EventCreate, default_user_id: int) -> Event:
    """Create a new timeline event and record an audit log entry."""
    target_user_id = payload.user_id or default_user_id
    if db.get(User, target_user_id) is None:
        raise UserNotFoundError(f"User {target_user_id} was not found.")

    event = Event(
        user_id=target_user_id,
        timestamp=payload.timestamp or utc_now(),
        type=payload.type.value,
        title=payload.title,
        content=payload.content,
    )
    db.add(event)
    db.flush()

    record_audit_log(
        db,
        user_id=target_user_id,
        action="CREATE_EVENT",
        event_type=payload.type.value,
        result="CREATED",
        details=f"Created event #{event.id}: {event.title}",
        commit=False,
    )
    db.commit()
    db.refresh(event)
    return event


def delete_event(db: Session, *, user_id: int, event_id: int) -> None:
    """Delete an existing event and record an audit log entry."""
    event = db.scalar(
        select(Event).where(Event.id == event_id, Event.user_id == user_id)
    )
    if event is None:
        raise EventNotFoundError(f"Event {event_id} was not found.")

    event_type = event.type
    event_title = event.title
    db.delete(event)
    record_audit_log(
        db,
        user_id=user_id,
        action="DELETE_EVENT",
        event_type=event_type,
        result="DELETED",
        details=f"Deleted event #{event_id}: {event_title}",
        commit=False,
    )
    db.commit()
