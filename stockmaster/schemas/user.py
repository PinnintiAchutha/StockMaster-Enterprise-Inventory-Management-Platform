"""User, Role, Permission, and Branch Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PermissionResponse(BaseModel):
    """Permission catalog entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    module: str
    description: str | None = None


class RoleBase(BaseModel):
    """Shared role attributes."""

    name: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=2, max_length=120)
    description: str | None = None


class RoleCreate(RoleBase):
    """Payload to create a custom role."""

    permission_codes: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    """Payload to update role details and permissions."""

    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    is_active: bool | None = None
    permission_codes: list[str] | None = None


class RoleResponse(RoleBase):
    """Role representation with assigned permission codes."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_system_role: bool
    is_active: bool
    permission_codes: list[str] = Field(default_factory=list)
    created_at: datetime


class BranchBase(BaseModel):
    """Shared branch attributes."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    is_headquarters: bool = False


class BranchCreate(BranchBase):
    """Payload to create a branch."""


class BranchUpdate(BaseModel):
    """Payload to update a branch."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    is_active: bool | None = None


class BranchResponse(BranchBase):
    """Branch API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    """Payload to create a new platform user."""

    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    phone: str | None = None
    password: str = Field(min_length=8, max_length=128)
    role_id: int
    branch_id: int | None = None
    is_superuser: bool = False


class UserUpdate(BaseModel):
    """Payload to update an existing user."""

    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = None
    role_id: int | None = None
    branch_id: int | None = None
    is_active: bool | None = None
    must_change_password: bool | None = None


class UserResponse(BaseModel):
    """User API response (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: str
    phone: str | None = None
    role_id: int
    branch_id: int | None = None
    is_superuser: bool
    is_active: bool
    failed_login_attempts: int
    last_login_at: datetime | None = None
    created_at: datetime
