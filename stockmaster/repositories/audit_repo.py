"""AuditLog, LoginHistory, Notification, ReportExecution, and SystemSetting repositories."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.audit import (
    AuditLog,
    LoginHistory,
    Notification,
    ReportExecution,
    SystemSetting,
)
from stockmaster.repositories.base import BaseRepository


class AuditLogRepository(BaseRepository[AuditLog]):
    """Data access for immutable audit logs."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, AuditLog)


class LoginHistoryRepository(BaseRepository[LoginHistory]):
    """Data access for login history."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, LoginHistory)


class NotificationRepository(BaseRepository[Notification]):
    """Data access for user and system notifications."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Notification)


class ReportExecutionRepository(BaseRepository[ReportExecution]):
    """Data access for generated report history."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, ReportExecution)


class SystemSettingRepository(BaseRepository[SystemSetting]):
    """Data access for system settings."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, SystemSetting)

    def get_by_key(self, key: str) -> SystemSetting | None:
        """Fetch a setting by its unique key."""
        stmt = select(SystemSetting).where(SystemSetting.key == key.strip())
        return self.db.execute(stmt).scalar_one_or_none()
