"""Authentication and session schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """Credentials payload for user authentication."""

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    """Refresh token exchange payload."""

    refresh_token: str = Field(min_length=10)


class ChangePasswordRequest(BaseModel):
    """Password change request for authenticated users."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserProfileResponse(BaseModel):
    """Authenticated user profile returned with tokens or /me."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: str
    role_name: str
    branch_id: int | None = None
    is_superuser: bool
    permissions: list[str] = Field(default_factory=list)
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    """JWT access and refresh token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserProfileResponse
