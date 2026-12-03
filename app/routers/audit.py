"""Read-only audit log API route."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import AuditLogRead, PaginatedAuditLogsResponse
from app.services.audit import list_audit_logs

router = APIRouter(prefix="/audit-log", tags=["Audit Log"])


@router.get(
    "",
    response_model=PaginatedAuditLogsResponse,
    summary="Read-only view of privacy and data access audit entries",
)
def get_audit_log_endpoint(
    limit: int = Query(default=50, ge=1, le=200, description="Maximum entries per page."),
    offset: int = Query(default=0, ge=0, description="Number of entries to skip."),
    user_id: int | None = Query(default=None, gt=0, description="Target user ID (defaults to demo user)."),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedAuditLogsResponse:
    """Return read-only audit log entries ordered newest-first."""
    target_user_id = user_id or settings.default_user_id
    items, total = list_audit_logs(db, user_id=target_user_id, limit=limit, offset=offset)
    return PaginatedAuditLogsResponse(
        items=[AuditLogRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + len(items)) < total,
    )
