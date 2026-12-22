"""Audit logging and login history service."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.models.audit import AuditLog, LoginHistory
from stockmaster.repositories.audit_repo import AuditLogRepository, LoginHistoryRepository


class AuditService:
    """Handles immutable audit trail and authentication history recording."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit_repo = AuditLogRepository(db)
        self.login_repo = LoginHistoryRepository(db)

    def log_action(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | int | None = None,
        user_id: int | None = None,
        username: str | None = None,
        old_values: dict[str, Any] | None = None,
        new_values: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        """Record an audit log entry."""
        entry = AuditLog(
            user_id=user_id,
            username=username,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            old_values=json.dumps(old_values, default=str) if old_values else None,
            new_values=json.dumps(new_values, default=str) if new_values else None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return self.audit_repo.create(entry)

    def record_login(
        self,
        *,
        username: str,
        success: bool,
        user_id: int | None = None,
        failure_reason: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> LoginHistory:
        """Record a login attempt (success or failure)."""
        entry = LoginHistory(
            user_id=user_id,
            username=username,
            success=success,
            failure_reason=failure_reason,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return self.login_repo.create(entry)

    def list_audit_logs(
        self,
        params: PaginationParams,
        *,
        entity_type: str | None = None,
        action: str | None = None,
        user_id: int | None = None,
    ) -> PaginatedResponse[AuditLog]:
        """List paginated audit logs with optional filters."""
        filters = []
        if entity_type:
            filters.append(AuditLog.entity_type == entity_type)
        if action:
            filters.append(AuditLog.action == action)
        if user_id is not None:
            filters.append(AuditLog.user_id == user_id)
        return self.audit_repo.paginate(params, filters=filters)

    def list_login_history(
        self,
        params: PaginationParams,
        *,
        username: str | None = None,
        success: bool | None = None,
    ) -> PaginatedResponse[LoginHistory]:
        """List paginated login attempts."""
        filters = []
        if username:
            filters.append(LoginHistory.username == username)
        if success is not None:
            filters.append(LoginHistory.success.is_(success))
        return self.login_repo.paginate(params, filters=filters)
