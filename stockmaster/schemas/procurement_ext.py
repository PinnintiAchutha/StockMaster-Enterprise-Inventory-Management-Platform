"""Pydantic v2 schemas for Purchase Approvals, Supplier Lead-Time, and Purchase Planning."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ApprovalPolicyCreate(BaseModel):
    """Payload to create a PO approval threshold policy."""

    name: str = Field(min_length=2, max_length=120)
    required_role: str = Field(min_length=2, max_length=64)
    min_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    max_amount: Decimal | None = Field(default=None, ge=Decimal("0"))
    requires_dual_approval: bool = False


class ApprovalPolicyResponse(ApprovalPolicyCreate):
    """PO approval policy response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool


class ApprovalRequestResponse(BaseModel):
    """PO approval workflow request response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_order_id: int
    policy_id: int | None = None
    required_role: str
    status: str
    requested_by: int | None = None
    reviewed_by: int | None = None
    comments: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


class LeadTimeLogCreate(BaseModel):
    """Payload to record a supplier delivery lead-time observation."""

    supplier_id: int
    product_id: int | None = None
    purchase_order_id: int | None = None
    expected_days: int = Field(ge=0)
    actual_days: int = Field(ge=0)


class LeadTimeLogResponse(BaseModel):
    """Supplier lead-time log response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    product_id: int | None = None
    purchase_order_id: int | None = None
    expected_days: int
    actual_days: int
    variance_days: int
    recorded_at: datetime


class PurchasePlanRequest(BaseModel):
    """Parameters for generating a budget-constrained purchase plan."""

    warehouse_id: int | None = None
    max_budget: Decimal | None = Field(default=None, gt=Decimal("0"))
    auto_draft_pos: bool = False
    default_supplier_id: int | None = None
