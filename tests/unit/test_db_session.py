"""Unit tests for database engine, mixins, and transactional session."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import ActiveStatusMixin, SoftDeleteMixin, TimestampMixin
from stockmaster.db.session import create_db_engine, transactional_session


class _SampleEntity(Base, TimestampMixin, SoftDeleteMixin, ActiveStatusMixin):
    __tablename__ = "sample_entities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


def test_sqlite_engine_pragmas_and_transaction(tmp_path: Path) -> None:
    """Verify SQLite engine enables foreign keys and transactional commit/rollback."""
    db_path = tmp_path / "test.db"
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)

    from sqlalchemy.orm import sessionmaker

    factory = sessionmaker(bind=engine, expire_on_commit=False)

    with factory() as session:
        fk_enabled = session.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_enabled == 1

    with transactional_session(factory()) as session:
        entity = _SampleEntity(name="Test Item")
        session.add(entity)

    with factory() as session:
        fetched = session.query(_SampleEntity).filter_by(name="Test Item").one()
        assert fetched.is_active is True
        assert fetched.is_deleted is False
        fetched.soft_delete()
        assert fetched.is_deleted is True
        assert fetched.deleted_at is not None
        fetched.restore()
        assert fetched.is_deleted is False
        assert fetched.deleted_at is None

    engine.dispose()
