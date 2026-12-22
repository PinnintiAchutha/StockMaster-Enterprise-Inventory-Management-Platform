"""Audit, LoginHistory, Notification, and SystemSetting schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    """Audit log entry response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None = None
    username: str | None = None
    action: str
    entity_type: str
    entity_id: str | None = None
    old_values: str | None = None
    new_values: str | None = None
    ip_address: str | None = None
    occurred_at: datetime


class LoginHistoryResponse(BaseModel):
    """Login attempt history response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None = None
    username: str
    success: bool
    failure_reason: str | None = None
    ip_address: str | None = None
    attempted_at: datetime


class NotificationResponse(BaseModel):
    """System alert/notification response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None = None
    notification_type: str
    severity: str
    title: str
    message: str
    entity_type: str | None = None
    entity_id: int | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class SystemSettingUpdate(BaseModel):
    """Payload to update a system setting."""

    value: str
    description: str | None = None


class SystemSettingResponse(BaseModel):
    """System setting API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    value: str
    value_type: str
    category: str
    description: str | None = None
    is_public: bool
