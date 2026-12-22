"""Pydantic v2 schemas for Variants, Barcode Scanning, Vendor Contracts, and Price Lists."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ProductVariantCreate(BaseModel):
    """Payload to create a product variant."""

    product_id: int
    variant_sku: str = Field(min_length=3, max_length=64)
    barcode: str | None = Field(default=None, max_length=64)
    attributes: dict[str, str] = Field(default_factory=dict)
    additional_cost: Decimal = Field(default=Decimal("0.00"))
    additional_price: Decimal = Field(default=Decimal("0.00"))
    stock_quantity: int = Field(default=0, ge=0)


class ProductVariantResponse(BaseModel):
    """Product variant API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    variant_sku: str
    barcode: str | None = None
    attributes_json: str
    additional_cost: Decimal
    additional_price: Decimal
    stock_quantity: int
    is_active: bool


class ScanSessionCreate(BaseModel):
    """Payload to open a barcode scanning session."""

    workflow_type: str = Field(pattern="^(receiving|picking|cycle_count)$")
    warehouse_id: int


class ScanEventCreate(BaseModel):
    """Payload to record a scanned barcode inside a session."""

    barcode_value: str = Field(min_length=2, max_length=64)
    quantity: int = Field(default=1, gt=0)


class ScanSessionResponse(BaseModel):
    """Barcode scan session response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_code: str
    workflow_type: str
    warehouse_id: int
    status: str
    total_scans: int
    closed_at: datetime | None = None


class ScanEventResponse(BaseModel):
    """Barcode scan event response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    barcode_value: str
    product_id: int | None = None
    quantity: int
    matched: bool
    scanned_at: datetime


class VendorContractCreate(BaseModel):
    """Payload to create a supplier vendor contract."""

    supplier_id: int
    title: str = Field(min_length=3, max_length=180)
    start_date: date
    end_date: date
    sla_lead_time_days: int = Field(default=7, ge=1)
    min_annual_commitment: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    discount_rebate_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"), le=Decimal("50"))
    terms_notes: str | None = None


class VendorContractResponse(BaseModel):
    """Vendor contract API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    contract_number: str
    supplier_id: int
    title: str
    start_date: date
    end_date: date
    sla_lead_time_days: int
    min_annual_commitment: Decimal
    discount_rebate_pct: Decimal
    status: str
    terms_notes: str | None = None


class PriceListCreate(BaseModel):
    """Payload to create a B2B/wholesale price list."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    customer_type: str = Field(default="wholesale", pattern="^(business|individual|wholesale)$")
    currency: str = Field(default="USD", min_length=3, max_length=3)
    is_default: bool = False


class PriceListItemCreate(BaseModel):
    """Payload to set a product price override in a price list."""

    product_id: int
    unit_price: Decimal = Field(ge=Decimal("0"))
    min_qty: int = Field(default=1, ge=1)


class PriceListResponse(PriceListCreate):
    """Price list API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool


class PriceListItemResponse(PriceListItemCreate):
    """Price list item response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    price_list_id: int
