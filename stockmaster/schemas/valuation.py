"""Pydantic v2 schemas for Advanced Valuation, Shelf-Life Quarantine, and Serial Lifecycle."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CostLayerCreate(BaseModel):
    """Payload to record an inventory cost layer with optional landed cost."""

    product_id: int
    warehouse_id: int
    layer_date: date | None = None
    quantity: int = Field(gt=0)
    base_unit_cost: Decimal = Field(ge=Decimal("0"))
    total_landed_charges: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    reference_number: str | None = None


class CostLayerResponse(BaseModel):
    """Inventory cost layer API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    warehouse_id: int
    layer_date: date
    original_quantity: int
    remaining_quantity: int
    base_unit_cost: Decimal
    landed_cost_per_unit: Decimal
    effective_unit_cost: Decimal
    reference_number: str | None = None


class ValuationSnapshotResponse(BaseModel):
    """Point-in-time valuation snapshot comparing FIFO, LIFO, WAC, and GMROI."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    snapshot_date: date
    product_id: int
    warehouse_id: int | None = None
    total_quantity: int
    fifo_value: Decimal
    lifo_value: Decimal
    wac_value: Decimal
    gmroi: Decimal


class QuarantineCreate(BaseModel):
    """Payload to place a batch into quarantine."""

    batch_id: int
    quantity: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=500)


class QuarantineResponse(BaseModel):
    """Batch quarantine record response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    quarantine_number: str
    batch_id: int
    quarantined_quantity: int
    reason: str
    status: str
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    created_at: datetime


class SerialEventCreate(BaseModel):
    """Payload to record a lifecycle event on a serial number."""

    event_type: str = Field(pattern="^(received|transferred|sold|returned|repaired|scrapped)$")
    warehouse_id: int | None = None
    reference_number: str | None = None
    notes: str | None = None


class SerialEventResponse(BaseModel):
    """Serial lifecycle event response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    serial_id: int
    event_type: str
    warehouse_id: int | None = None
    reference_number: str | None = None
    notes: str | None = None
    occurred_at: datetime
