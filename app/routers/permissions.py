"""Privacy permission routes for viewing and toggling category access."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import EventType, PermissionRead, PermissionUpdate
from app.services.permissions import (
    UserNotFoundError,
    get_user_permissions,
    update_permission,
)

router = APIRouter(prefix="/permissions", tags=["Privacy Permissions"])


@router.get(
    "",
    response_model=list[PermissionRead],
    summary="Get all category privacy permissions",
    responses={404: {"description": "User not found."}},
)
def list_permissions_endpoint(
    user_id: int | None = Query(default=None, gt=0, description="Target user ID (defaults to demo user)."),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[PermissionRead]:
    """Return ON/OFF permission states for conversation, location, physiological, and note."""
    target_user_id = user_id or settings.default_user_id
    try:
        rows = get_user_permissions(db, user_id=target_user_id)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return [PermissionRead.model_validate(row) for row in rows]


@router.patch(
    "/{event_type}",
    response_model=PermissionRead,
    summary="Turn a category privacy permission ON or OFF",
    responses={404: {"description": "User not found."}},
)
def update_permission_endpoint(
    event_type: EventType,
    payload: PermissionUpdate,
    user_id: int | None = Query(default=None, gt=0, description="Target user ID (defaults to demo user)."),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PermissionRead:
    """Update a category permission and write an audit log entry."""
    target_user_id = user_id or settings.default_user_id
    try:
        permission = update_permission(
            db,
            user_id=target_user_id,
            event_type=event_type,
            enabled=payload.enabled,
        )
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return PermissionRead.model_validate(permission)
