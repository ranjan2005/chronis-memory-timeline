"""FastAPI entrypoint for the Chronis Mini Privacy-Aware Memory Timeline."""

from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import audit, events, permissions
from app.seed import seed_database

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize schema and optionally seed demo data on startup."""
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_database(db, default_user_id=settings.default_user_id, seed_events=True)
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Mini Privacy-Aware Memory Timeline API with backend-enforced category "
            "permissions and a read-only audit trail."
        ),
        lifespan=lifespan,
    )

    application.include_router(events.router)
    application.include_router(permissions.router)
    application.include_router(audit.router)

    @application.get("/health", tags=["Health"], summary="Service health check")
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    if FRONTEND_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

        @application.get("/", include_in_schema=False)
        def serve_frontend() -> FileResponse:
            return FileResponse(FRONTEND_DIR / "index.html")

    return application


app = create_app()
