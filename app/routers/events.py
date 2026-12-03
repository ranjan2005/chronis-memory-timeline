"""Event API routes with backend-enforced category privacy."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import (
    DeleteEventResponse,
    EventCreate,
    EventRead,
    EventType,
    PaginatedEventsResponse,
    SortOrder,
)
from app.services.events import (
    CategoryPermissionDeniedError,
    EventNotFoundError,
    create_event,
    delete_event,
    get_event_by_id,
    list_events,
)
from app.services.permissions import UserNotFoundError

router = APIRouter(prefix="/events", tags=["Events"])


@router.get(
    "",
    response_model=PaginatedEventsResponse,
    summary="List permitted timeline events",
    responses={
        403: {"description": "Requested event category is turned OFF in privacy settings."},
        404: {"description": "User not found."},
    },
)
def get_events_endpoint(
    type: EventType | None = Query(default=None, description="Optional category filter."),
    limit: int = Query(default=20, ge=1, le=100, description="Maximum items per page."),
    offset: int = Query(default=0, ge=0, description="Number of items to skip."),
    order: SortOrder = Query(default=SortOrder.ASC, description="Chronological sort order."),
    user_id: int | None = Query(default=None, gt=0, description="Target user ID (defaults to demo user)."),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedEventsResponse:
    """Return chronological events for categories currently enabled in privacy controls."""
    target_user_id = user_id or settings.default_user_id
    try:
        items, total = list_events(
            db,
            user_id=target_user_id,
            event_type=type,
            limit=limit,
            offset=offset,
            order=order,
        )
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CategoryPermissionDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return PaginatedEventsResponse(
        items=[EventRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
    )


@router.get(
    "/{event_id}",
    response_model=EventRead,
    summary="Fetch a single event by ID",
    responses={
        403: {"description": "Event's category is turned OFF in privacy settings."},
        404: {"description": "Event not found."},
    },
)
def get_event_endpoint(
    event_id: int = Path(..., gt=0, description="Unique event ID."),
    user_id: int | None = Query(default=None, gt=0, description="Target user ID (defaults to demo user)."),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EventRead:
    """Return a single event only if its category permission is enabled."""
    target_user_id = user_id or settings.default_user_id
    try:
        event = get_event_by_id(db, user_id=target_user_id, event_id=event_id)
    except EventNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CategoryPermissionDeniedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return EventRead.model_validate(event)


@router.post(
    "",
    response_model=EventRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new timeline event",
    responses={404: {"description": "User not found."}},
)
def create_event_endpoint(
    payload: EventCreate,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> EventRead:
    """Store a new event in the database and log creation in the audit trail."""
    try:
        event = create_event(db, payload=payload, default_user_id=settings.default_user_id)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return EventRead.model_validate(event)


@router.delete(
    "/{event_id}",
    response_model=DeleteEventResponse,
    summary="Delete an event by ID",
    responses={404: {"description": "Event not found."}},
)
def delete_event_endpoint(
    event_id: int = Path(..., gt=0, description="Unique event ID."),
    user_id: int | None = Query(default=None, gt=0, description="Target user ID (defaults to demo user)."),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DeleteEventResponse:
    """Delete an event and record the deletion in the audit log."""
    target_user_id = user_id or settings.default_user_id
    try:
        delete_event(db, user_id=target_user_id, event_id=event_id)
    except EventNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DeleteEventResponse(deleted=True, id=event_id)
