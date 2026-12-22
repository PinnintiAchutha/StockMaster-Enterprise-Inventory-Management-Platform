"""Pydantic v2 schemas for Multi-Tenant Organizations and Branch Operations."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrganizationCreate(BaseModel):
    """Payload to register a new tenant organization."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=180)
    slug: str = Field(min_length=2, max_length=80, pattern="^[a-z0-9-]+$")
    plan_tier: str = Field(default="enterprise", pattern="^(starter|growth|enterprise)$")
    tax_id: str | None = None
    primary_currency: str = Field(default="USD", min_length=3, max_length=3)
    max_users: int = Field(default=100, ge=1)
    max_warehouses: int = Field(default=25, ge=1)
    max_products: int = Field(default=50000, ge=1)
    contact_email: EmailStr | None = None
    notes: str | None = None


class OrganizationUpdate(BaseModel):
    """Payload to update an existing tenant organization."""

    name: str | None = Field(default=None, min_length=2, max_length=180)
    plan_tier: str | None = Field(default=None, pattern="^(starter|growth|enterprise)$")
    primary_currency: str | None = Field(default=None, min_length=3, max_length=3)
    max_users: int | None = Field(default=None, ge=1)
    max_warehouses: int | None = Field(default=None, ge=1)
    max_products: int | None = Field(default=None, ge=1)
    is_active: bool | None = None
    notes: str | None = None


class OrganizationResponse(BaseModel):
    """Tenant organization API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    slug: str
    plan_tier: str
    tax_id: str | None = None
    primary_currency: str
    max_users: int
    max_warehouses: int
    max_products: int
    is_suspended: bool
    suspension_reason: str | None = None
    contact_email: str | None = None
    is_active: bool
    created_at: datetime


class TenantQuotaResponse(BaseModel):
    """Current resource consumption vs configured tenant quotas."""

    organization_id: int
    organization_name: str
    branches_count: int
    warehouses_used: int
    warehouses_limit: int
    users_used: int
    users_limit: int
    products_used: int
    products_limit: int
    is_within_quotas: bool


class BranchBudgetCreate(BaseModel):
    """Payload to set or update a branch fiscal period budget."""

    fiscal_period: str = Field(min_length=4, max_length=16)
    allocated_budget: Decimal = Field(gt=Decimal("0"))
    notes: str | None = None


class BranchBudgetResponse(BaseModel):
    """Branch budget API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    branch_id: int
    fiscal_period: str
    allocated_budget: Decimal
    actual_spend: Decimal
    remaining_budget: Decimal
    utilization_percent: float
    notes: str | None = None


class BranchPnLResponse(BaseModel):
    """Branch-level Profit & Loss and inventory summary."""

    branch_id: int
    branch_code: str
    branch_name: str
    warehouse_count: int
    user_count: int
    inventory_value: Decimal
    purchase_spend: Decimal
    sales_revenue: Decimal
    gross_cash_margin: Decimal
