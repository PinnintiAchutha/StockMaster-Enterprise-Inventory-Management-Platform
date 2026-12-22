"""Pydantic schemas for Sales Territories, Commissions, Alert Rules & Slotting."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TerritoryCreate(BaseModel):
    """Create a sales territory."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    region: str = Field(min_length=2, max_length=80)
    country: str = Field(default="US", min_length=2, max_length=80)
    manager_name: str | None = Field(default=None, max_length=100)
    target_revenue: Decimal = Field(default=Decimal("0.00"), ge=0)


class TerritoryResponse(BaseModel):
    """Response schema for a sales territory."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    region: str
    country: str
    manager_name: str | None
    target_revenue: Decimal
    is_active: bool


class CommissionRuleCreate(BaseModel):
    """Create a tiered sales commission rule."""

    rule_code: str = Field(min_length=2, max_length=40)
    territory_id: int | None = None
    tier_min_revenue: Decimal = Field(default=Decimal("0.00"), ge=0)
    commission_rate_pct: Decimal = Field(gt=0, le=50)
    bonus_flat_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


class CommissionRuleResponse(BaseModel):
    """Response schema for a commission rule."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    territory_id: int | None
    tier_min_revenue: Decimal
    commission_rate_pct: Decimal
    bonus_flat_amount: Decimal
    is_active: bool


class CommissionCalculateInput(BaseModel):
    """Input to calculate and accrue commission for a sales order."""

    sales_order_id: int
    rep_username: str = Field(min_length=2, max_length=64)
    territory_id: int | None = None


class CommissionLedgerResponse(BaseModel):
    """Response schema for a commission ledger entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sales_order_id: int
    territory_id: int | None
    rep_username: str
    order_amount: Decimal
    commission_rate_pct: Decimal
    commission_amount: Decimal
    status: str
    approved_at: datetime | None


class AlertRuleCreate(BaseModel):
    """Create a local operational alert rule."""

    rule_code: str = Field(min_length=2, max_length=48)
    name: str = Field(min_length=2, max_length=120)
    metric_key: Literal[
        "stock_on_hand",
        "days_until_stockout",
        "defect_rate_pct",
        "budget_utilization_pct",
        "credit_utilization_pct",
    ]
    operator: Literal["lt", "lte", "gt", "gte", "eq"]
    threshold_value: Decimal
    severity: Literal["info", "warning", "critical"] = "warning"
    description: str | None = None


class AlertRuleResponse(BaseModel):
    """Response schema for an alert rule."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    name: str
    metric_key: str
    operator: str
    threshold_value: Decimal
    severity: str
    description: str | None
    is_active: bool
    last_triggered_at: datetime | None


class AlertEvaluationResult(BaseModel):
    """Outcome of evaluating a single alert rule against observed metrics."""

    rule_code: str
    name: str
    metric_key: str
    observed_value: float
    threshold_value: float
    operator: str
    severity: str
    triggered: bool


class SlottingRecommendation(BaseModel):
    """Recommended bin slotting tier for a product based on velocity."""

    product_id: int
    sku: str
    product_name: str
    velocity_units_30d: int
    velocity_class: Literal["fast", "medium", "slow"]
    recommended_zone_type: str
    recommended_bin_code: str | None
    rationale: str


class PickPathStop(BaseModel):
    """Single stop in an optimized warehouse pick path."""

    sequence: int
    bin_code: str
    aisle: str
    rack: str
    shelf: str
    distance_from_prev: int


class PickPathPlan(BaseModel):
    """Optimized warehouse pick-path sequence."""

    warehouse_id: int
    total_stops: int
    total_manhattan_distance: int
    stops: list[PickPathStop]
