"""Pydantic v2 schemas for Pick-Pack-Ship, RMA, and Pricing/Tax Engine."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class FulfillmentWaveCreate(BaseModel):
    """Payload to start a Pick-Pack-Ship fulfillment wave."""

    sales_order_id: int
    notes: str | None = None


class FulfillmentWaveResponse(BaseModel):
    """Fulfillment wave response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    wave_number: str
    sales_order_id: int
    warehouse_id: int
    status: str
    carrier: str | None = None
    tracking_number: str | None = None
    picked_at: datetime | None = None
    packed_at: datetime | None = None
    shipped_at: datetime | None = None
    created_at: datetime


class RMACreate(BaseModel):
    """Payload to submit a customer RMA request."""

    sales_order_id: int
    product_id: int
    quantity: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)


class RMAInspectRequest(BaseModel):
    """Payload to inspect an approved RMA and record grading."""

    inspection_grade: str = Field(pattern="^(A_new|B_open_box|C_damaged)$")
    refund_amount: Decimal = Field(ge=Decimal("0"))


class RMAResponse(BaseModel):
    """RMA request response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    rma_number: str
    sales_order_id: int
    customer_id: int
    product_id: int
    warehouse_id: int
    quantity: int
    status: str
    inspection_grade: str | None = None
    refund_amount: Decimal
    credit_memo_number: str | None = None
    reason: str
    resolved_at: datetime | None = None
    created_at: datetime


class TieredDiscountCreate(BaseModel):
    """Payload to create a volume-based tiered discount."""

    name: str = Field(min_length=2, max_length=120)
    product_id: int | None = None
    category_id: int | None = None
    min_quantity: int = Field(ge=1)
    discount_percent: Decimal = Field(gt=Decimal("0"), le=Decimal("90"))


class TieredDiscountResponse(TieredDiscountCreate):
    """Tiered discount response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool


class PriceQuoteRequest(BaseModel):
    """Payload to calculate final price with tiered discounts and taxes."""

    product_id: int
    quantity: int = Field(gt=0)
    promo_code: str | None = None
    compound_tax: bool = False
