"""Idempotent database seeding for the demo user, permissions, and sample events."""

from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Event, Permission, User
from app.schemas import EventType


SAMPLE_DAY_EVENTS: list[dict] = [
    {
        "timestamp": datetime(2026, 12, 3, 7, 15, tzinfo=timezone.utc),
        "type": EventType.PHYSIOLOGICAL.value,
        "title": "Morning Recovery & Resting Heart Rate",
        "content": "Resting HR 56 bpm, HRV 68 ms, 7h 35m sleep quality score 86/100.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 8, 10, tzinfo=timezone.utc),
        "type": EventType.NOTE.value,
        "title": "Daily Priorities",
        "content": "Finish Chronis privacy enforcement design, review API contracts, and run integration tests.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 8, 45, tzinfo=timezone.utc),
        "type": EventType.LOCATION.value,
        "title": "Commute to Workspace",
        "content": "Arrived at Indiranagar 100ft Road Studio after a 22-minute walk.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
        "type": EventType.CONVERSATION.value,
        "title": "Architecture Sync with Maya",
        "content": "Agreed that category permissions must be enforced in the backend service layer before pagination.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 12, 30, tzinfo=timezone.utc),
        "type": EventType.PHYSIOLOGICAL.value,
        "title": "Midday Walk & Stress Check",
        "content": "1,850 steps over 18 minutes; average heart rate 94 bpm, stress level low.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 13, 15, tzinfo=timezone.utc),
        "type": EventType.LOCATION.value,
        "title": "Lunch Stop",
        "content": "Checked in near Third Wave Coffee Roasters, 12th Main.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 15, 20, tzinfo=timezone.utc),
        "type": EventType.CONVERSATION.value,
        "title": "Product Review Call with Aarav",
        "content": "Confirmed audit logs should capture permission toggles and denied category reads.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 16, 40, tzinfo=timezone.utc),
        "type": EventType.NOTE.value,
        "title": "Edge Case Reminder",
        "content": "Verify GET /events/{id} returns HTTP 403 when the event's category is turned OFF.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 18, 25, tzinfo=timezone.utc),
        "type": EventType.LOCATION.value,
        "title": "Evening Return Home",
        "content": "Left workspace and reached home neighborhood at 18:25 UTC.",
    },
    {
        "timestamp": datetime(2026, 12, 3, 19, 10, tzinfo=timezone.utc),
        "type": EventType.PHYSIOLOGICAL.value,
        "title": "Evening Run Summary",
        "content": "4.2 km run in 24 minutes; peak HR 161 bpm, average HR 144 bpm.",
    },
]


def ensure_user_and_permissions(db: Session, user_id: int) -> User:
    """Ensure the demo user and all four default category permissions exist."""
    user = db.get(User, user_id)
    if user is None:
        user = User(
            id=user_id,
            username="demo_user",
            display_name="Alex Rivera",
        )
        db.add(user)
        db.flush()

    existing_types = set(
        db.scalars(select(Permission.event_type).where(Permission.user_id == user.id)).all()
    )
    for event_type in EventType:
        if event_type.value not in existing_types:
            db.add(
                Permission(
                    user_id=user.id,
                    event_type=event_type.value,
                    enabled=True,
                )
            )
    db.flush()
    return user


def seed_database(db: Session, default_user_id: int = 1, seed_events: bool = True) -> None:
    """Seed initial demo user, default ON permissions, and sample events if empty."""
    user = ensure_user_and_permissions(db, default_user_id)

    if seed_events:
        has_events = db.scalar(
            select(Event.id).where(Event.user_id == user.id).limit(1)
        )
        if has_events is None:
            for item in SAMPLE_DAY_EVENTS:
                db.add(
                    Event(
                        user_id=user.id,
                        timestamp=item["timestamp"],
                        type=item["type"],
                        title=item["title"],
                        content=item["content"],
                    )
                )
            db.add(
                AuditLog(
                    user_id=user.id,
                    action="SYSTEM_SEED",
                    event_type="all",
                    result="INITIALIZED",
                    details="Seeded demo user, 4 default ON permissions, and 10 sample timeline events.",
                )
            )

    db.commit()
