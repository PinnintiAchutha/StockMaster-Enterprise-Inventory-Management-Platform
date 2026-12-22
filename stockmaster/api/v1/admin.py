"""Enterprise admin endpoints: Notifications, Audit Logs, Login History, Settings, Backups."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import get_current_user, require_permission
from stockmaster.core.constants import AuditAction
from stockmaster.core.pagination import PaginatedResponse, PaginationParams
from stockmaster.db.session import get_db
from stockmaster.models.audit import Notification
from stockmaster.models.user import User
from stockmaster.repositories.audit_repo import NotificationRepository, SystemSettingRepository
from stockmaster.schemas.audit import (
    AuditLogResponse,
    LoginHistoryResponse,
    NotificationResponse,
    SystemSettingResponse,
    SystemSettingUpdate,
)
from stockmaster.services.audit_service import AuditService
from stockmaster.services.backup_service import BackupService

router = APIRouter(prefix="/admin", tags=["Administration & Security"])


@router.get("/notifications", response_model=PaginatedResponse[NotificationResponse])
def list_notifications(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    unread_only: bool = False,
    _actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[NotificationResponse]:
    """List system notifications (low stock, expiry, overstock)."""
    filters = [Notification.is_read.is_(False)] if unread_only else []
    res = NotificationRepository(db).paginate(
        PaginationParams(page=page, page_size=page_size), filters=filters
    )
    return PaginatedResponse[NotificationResponse](
        items=[NotificationResponse.model_validate(n) for n in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    _actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    """Mark a notification as read."""
    repo = NotificationRepository(db)
    notif = repo.get_or_404(notification_id)
    notif.is_read = True
    notif.read_at = datetime.now(UTC)
    db.commit()
    db.refresh(notif)
    return NotificationResponse.model_validate(notif)


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogResponse])
def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    entity_type: str | None = None,
    action: str | None = None,
    _actor: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogResponse]:
    """List immutable audit log records."""
    res = AuditService(db).list_audit_logs(
        PaginationParams(page=page, page_size=page_size), entity_type=entity_type, action=action
    )
    return PaginatedResponse[AuditLogResponse](
        items=[AuditLogResponse.model_validate(a) for a in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.get("/login-history", response_model=PaginatedResponse[LoginHistoryResponse])
def list_login_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    username: str | None = None,
    success: bool | None = None,
    _actor: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LoginHistoryResponse]:
    """List authentication attempt history."""
    res = AuditService(db).list_login_history(
        PaginationParams(page=page, page_size=page_size), username=username, success=success
    )
    return PaginatedResponse[LoginHistoryResponse](
        items=[LoginHistoryResponse.model_validate(item) for item in res.items],
        total=res.total,
        page=res.page,
        page_size=res.page_size,
        total_pages=res.total_pages,
    )


@router.get("/settings", response_model=list[SystemSettingResponse])
def list_settings(
    _actor: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> list[SystemSettingResponse]:
    """List all system settings."""
    return [SystemSettingResponse.model_validate(s) for s in SystemSettingRepository(db).list_all()]


@router.patch("/settings/{key}", response_model=SystemSettingResponse)
def update_setting(
    key: str,
    payload: SystemSettingUpdate,
    actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> SystemSettingResponse:
    """Update a system setting value."""
    repo = SystemSettingRepository(db)
    setting = repo.get_by_key(key)
    if setting is None:
        from stockmaster.core.exceptions import NotFoundError

        raise NotFoundError(f"Setting '{key}' not found.")
    old_val = setting.value
    setting.value = payload.value
    if payload.description is not None:
        setting.description = payload.description
    AuditService(db).log_action(
        action=AuditAction.UPDATE.value,
        entity_type="system_setting",
        entity_id=setting.key,
        user_id=actor.id,
        username=actor.username,
        old_values={"value": old_val},
        new_values={"value": payload.value},
    )
    db.commit()
    db.refresh(setting)
    return SystemSettingResponse.model_validate(setting)


@router.get("/backups")
def list_backups(
    _actor: User = Depends(require_permission("backup:manage")),
) -> list[dict[str, Any]]:
    """List available local database backups."""
    return BackupService().list_backups()


@router.post("/backups", status_code=201)
def create_backup(
    actor: User = Depends(require_permission("backup:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create a local ZIP backup of the database."""
    result = BackupService().create_backup(label="api")
    AuditService(db).log_action(
        action=AuditAction.BACKUP.value,
        entity_type="database",
        entity_id=result["filename"],
        user_id=actor.id,
        username=actor.username,
    )
    db.commit()
    return result


@router.post("/backups/{filename}/restore")
def restore_backup(
    filename: str,
    actor: User = Depends(require_permission("backup:manage")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Restore the database from a local ZIP backup."""
    AuditService(db).log_action(
        action=AuditAction.RESTORE.value,
        entity_type="database",
        entity_id=filename,
        user_id=actor.id,
        username=actor.username,
    )
    db.commit()
    return BackupService().restore_backup(filename)
