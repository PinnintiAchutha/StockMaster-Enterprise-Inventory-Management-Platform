"""Pytest fixtures for isolated SQLite test databases and FastAPI TestClient."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from stockmaster.api.app import create_app
from stockmaster.core.config import get_settings
from stockmaster.core.security import create_access_token
from stockmaster.db.base import Base
from stockmaster.db.init_db import init_database
from stockmaster.db.session import create_db_engine, get_db
from stockmaster.models.user import User


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Provide a clean, isolated SQLite database session with RBAC bootstrapped."""
    db_file = tmp_path / "test_stockmaster.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

    session = factory()
    init_database(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def api_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient backed by an isolated SQLite test database."""
    db_file = tmp_path / "api_test.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

    bootstrap_session = factory()
    init_database(bootstrap_session)
    bootstrap_session.close()

    settings = get_settings()
    settings.upload_dir = tmp_path / "uploads"
    settings.export_dir = tmp_path / "exports"
    settings.backup_dir = tmp_path / "backups"
    settings.ensure_directories()

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def admin_headers(db_session: Session) -> dict[str, str]:
    """Return Authorization headers for the seeded Super Admin user."""
    admin = db_session.query(User).filter_by(username="admin").one()
    token = create_access_token(
        admin.id,
        role=admin.role.name,
        permissions=admin.role.permission_codes,
        branch_id=admin.branch_id,
    )
    return {"Authorization": f"Bearer {token}"}
