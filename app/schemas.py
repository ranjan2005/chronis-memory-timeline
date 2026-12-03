"""Pydantic schemas for request validation and API responses."""

from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventType(str, Enum):
    """Supported Chronis event categories."""

    CONVERSATION = "conversation"
    LOCATION = "location"
    PHYSIOLOGICAL = "physiological"
    NOTE = "note"


class SortOrder(str, Enum):
    """Timeline chronological sort direction."""

    ASC = "asc"
    DESC = "desc"


def _normalize_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class EventCreate(BaseModel):
    """Payload to create a new timeline event."""

    user_id: int | None = Field(
        default=None,
        gt=0,
        description="Owner user ID. Defaults to the seeded demo user if omitted.",
    )
    timestamp: datetime | None = Field(
        default=None,
        description="Event timestamp in ISO-8601 format. Defaults to current UTC time.",
    )
    type: EventType = Field(..., description="Category of the event.")
    title: str = Field(..., min_length=1, max_length=200, description="Short event summary.")
    content: str = Field(..., min_length=1, max_length=5000, description="Detailed event payload.")

    @field_validator("title", "content")
    @classmethod
    def _reject_blank_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace only.")
        return cleaned

    @field_validator("timestamp")
    @classmethod
    def _normalize_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return _normalize_utc(value)


class EventRead(BaseModel):
    """Serialized timeline event returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    timestamp: datetime
    type: EventType
    title: str
    content: str
    created_at: datetime

    @field_validator("timestamp", "created_at")
    @classmethod
    def _ensure_utc(cls, value: datetime) -> datetime:
        return _normalize_utc(value)


class PaginatedEventsResponse(BaseModel):
    """Paginated list of permitted timeline events."""

    items: list[EventRead]
    total: int
    limit: int
    offset: int
    has_more: bool


class DeleteEventResponse(BaseModel):
    """Confirmation payload after deleting an event."""

    deleted: bool
    id: int


class PermissionRead(BaseModel):
    """Current privacy setting for a single event category."""

    model_config = ConfigDict(from_attributes=True)

    event_type: EventType
    enabled: bool
    updated_at: datetime

    @field_validator("updated_at")
    @classmethod
    def _ensure_utc(cls, value: datetime) -> datetime:
        return _normalize_utc(value)


class PermissionUpdate(BaseModel):
    """Request body to turn a category permission ON or OFF."""

    enabled: bool = Field(..., description="True to allow access, False to block access.")


class AuditLogRead(BaseModel):
    """Read-only audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    user_id: int
    action: str
    event_type: str
    result: str
    details: str | None = None

    @field_validator("timestamp")
    @classmethod
    def _ensure_utc(cls, value: datetime) -> datetime:
        return _normalize_utc(value)


class PaginatedAuditLogsResponse(BaseModel):
    """Paginated read-only audit log response."""

    items: list[AuditLogRead]
    total: int
    limit: int
    offset: int
    has_more: bool
