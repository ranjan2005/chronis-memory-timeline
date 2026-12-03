"""Pytest fixtures providing an isolated SQLite test database and FastAPI TestClient."""

from collections.abc import Generator
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, create_db_engine, get_db
from app.main import create_app
from app.seed import seed_database


@pytest.fixture()
def db_session_factory(tmp_path: Path):
    """Create an isolated temporary SQLite database and session factory per test."""
    db_file = tmp_path / "test_chronis.db"
    engine = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    with testing_session_local() as db:
        seed_database(db, default_user_id=1, seed_events=False)

    try:
        yield testing_session_local
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(db_session_factory) -> Generator[Session, None, None]:
    """Yield a direct SQLAlchemy session for database-level assertions."""
    with db_session_factory() as session:
        yield session


@pytest.fixture()
def client(db_session_factory) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient wired to the isolated test database."""
    application = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        with db_session_factory() as session:
            yield session

    application.dependency_overrides[get_db] = _override_get_db
    with TestClient(application) as test_client:
        yield test_client
    application.dependency_overrides.clear()
