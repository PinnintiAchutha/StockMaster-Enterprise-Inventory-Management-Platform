"""Pydantic v2 schemas for Stock Reservations, Backorders, and Bin Allocation."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StockReservationCreate(BaseModel):
    """Payload to create an explicit stock reservation."""

    product_id: int
    warehouse_id: int
    sales_order_id: int | None = None
    quantity: int = Field(gt=0)
    priority: str = Field(default="normal", pattern="^(normal|high|urgent)$")
    ttl_hours: int | None = Field(default=24, ge=1, le=720)
    notes: str | None = None


class StockReservationResponse(BaseModel):
    """Stock reservation API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reservation_number: str
    product_id: int
    warehouse_id: int
    sales_order_id: int | None = None
    quantity: int
    priority: str
    status: str
    expires_at: datetime | None = None
    released_at: datetime | None = None
    notes: str | None = None
    created_at: datetime


class BackorderCreate(BaseModel):
    """Payload to register a customer backorder."""

    product_id: int
    warehouse_id: int
    customer_id: int
    sales_order_id: int | None = None
    quantity_requested: int = Field(gt=0)
    notes: str | None = None


class BackorderResponse(BaseModel):
    """Backorder API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    backorder_number: str
    product_id: int
    warehouse_id: int
    customer_id: int
    sales_order_id: int | None = None
    quantity_requested: int
    quantity_fulfilled: int
    quantity_remaining: int
    status: str
    notes: str | None = None
    created_at: datetime


class BinPutawayRequest(BaseModel):
    """Payload to put away or pick stock at a specific warehouse bin."""

    bin_id: int
    product_id: int
    quantity: int = Field(gt=0)


class BinMoveRequest(BaseModel):
    """Payload to move stock between two bins."""

    source_bin_id: int
    destination_bin_id: int
    product_id: int
    quantity: int = Field(gt=0)


class BinInventoryResponse(BaseModel):
    """Bin-level inventory balance response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    bin_id: int
    product_id: int
    quantity: int
