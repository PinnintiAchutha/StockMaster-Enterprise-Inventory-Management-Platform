"""Pydantic schemas for Offline Currency FX Rates and Landed Cost Allocation."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CurrencyRateCreate(BaseModel):
    """Create or update an offline exchange rate."""

    base_currency: str = Field(min_length=3, max_length=8)
    quote_currency: str = Field(min_length=3, max_length=8)
    exchange_rate: Decimal = Field(gt=0)
    effective_date: date
    source: str = Field(default="manual", max_length=32)


class CurrencyRateResponse(BaseModel):
    """Response schema for an exchange rate record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    base_currency: str
    quote_currency: str
    exchange_rate: Decimal
    effective_date: date
    source: str


class CurrencyConvertResult(BaseModel):
    """Result of an offline currency conversion."""

    amount: Decimal
    from_currency: str
    to_currency: str
    rate_used: Decimal
    converted_amount: Decimal


class LandedCostVoucherCreate(BaseModel):
    """Create a landed cost voucher for a purchase order."""

    purchase_order_id: int
    freight_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    customs_duty: Decimal = Field(default=Decimal("0.00"), ge=0)
    insurance_cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    handling_fee: Decimal = Field(default=Decimal("0.00"), ge=0)
    allocation_method: Literal["by_value", "by_quantity"] = "by_value"
    notes: str | None = None


class LandedCostAllocationLineResponse(BaseModel):
    """Response schema for a landed cost allocation line."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    voucher_id: int
    product_id: int
    quantity: int
    base_unit_cost: Decimal
    allocated_overhead_total: Decimal
    allocated_overhead_per_unit: Decimal
    effective_landed_unit_cost: Decimal


class LandedCostVoucherResponse(BaseModel):
    """Response schema for a landed cost voucher."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    voucher_number: str
    purchase_order_id: int
    freight_cost: Decimal
    customs_duty: Decimal
    insurance_cost: Decimal
    handling_fee: Decimal
    total_landed_overhead: Decimal
    allocation_method: str
    status: str
    allocated_at: datetime | None
    notes: str | None
    lines: list[LandedCostAllocationLineResponse] = Field(default_factory=list)
