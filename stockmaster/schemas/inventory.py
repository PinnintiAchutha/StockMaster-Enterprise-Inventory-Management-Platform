"""Inventory, StockMovement, Adjustment, Reconciliation, Transfer, and Batch schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from stockmaster.core.constants import AdjustmentReason


class InventoryItemResponse(BaseModel):
    """Current inventory level for a product in a warehouse."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    warehouse_id: int
    bin_id: int | None = None
    quantity_on_hand: int
    quantity_reserved: int
    quantity_incoming: int
    quantity_available: int
    average_cost: Decimal
    stock_value: Decimal
    last_counted_at: datetime | None = None
    updated_at: datetime


class StockMovementResponse(BaseModel):
    """Stock movement ledger entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    warehouse_id: int
    batch_id: int | None = None
    movement_type: str
    quantity_change: int
    quantity_before: int
    quantity_after: int
    unit_cost: Decimal
    reference_type: str | None = None
    reference_id: int | None = None
    reference_number: str | None = None
    notes: str | None = None
    performed_by: int | None = None
    occurred_at: datetime


class StockAdjustmentCreate(BaseModel):
    """Payload to perform an audited stock adjustment."""

    product_id: int
    warehouse_id: int
    reason: AdjustmentReason
    quantity_delta: int
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))
    notes: str | None = None

    @field_validator("quantity_delta")
    @classmethod
    def _non_zero_delta(cls, value: int) -> int:
        if value == 0:
            raise ValueError("quantity_delta cannot be zero.")
        return value


class StockAdjustmentResponse(BaseModel):
    """Stock adjustment record response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    adjustment_number: str
    product_id: int
    warehouse_id: int
    reason: str
    quantity_before: int
    quantity_adjusted: int
    quantity_after: int
    unit_cost: Decimal
    notes: str | None = None
    created_at: datetime


class StockReconciliationCreate(BaseModel):
    """Payload to reconcile physical count against system stock."""

    warehouse_id: int
    product_id: int
    counted_quantity: int = Field(ge=0)
    notes: str | None = None


class StockReconciliationResponse(BaseModel):
    """Stock reconciliation result."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    reconciliation_number: str
    warehouse_id: int
    product_id: int
    system_quantity: int
    counted_quantity: int
    discrepancy: int
    discrepancy_value: Decimal
    status: str
    notes: str | None = None
    created_at: datetime


class StockTransferItemCreate(BaseModel):
    """Line item for a stock transfer request."""

    product_id: int
    quantity: int = Field(gt=0)


class StockTransferItemResponse(BaseModel):
    """Line item in a stock transfer response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: int
    received_quantity: int


class StockTransferCreate(BaseModel):
    """Payload to create an inter-warehouse stock transfer."""

    source_warehouse_id: int
    destination_warehouse_id: int
    items: list[StockTransferItemCreate] = Field(min_length=1)
    notes: str | None = None


class StockTransferResponse(BaseModel):
    """Stock transfer response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    transfer_number: str
    source_warehouse_id: int
    destination_warehouse_id: int
    status: str
    approved_at: datetime | None = None
    dispatched_at: datetime | None = None
    completed_at: datetime | None = None
    notes: str | None = None
    items: list[StockTransferItemResponse] = Field(default_factory=list)
    created_at: datetime


class ProductBatchCreate(BaseModel):
    """Payload to register a product batch/lot."""

    product_id: int
    warehouse_id: int
    batch_number: str = Field(min_length=2, max_length=64)
    manufacturing_date: date | None = None
    expiry_date: date | None = None
    initial_quantity: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=Decimal("0"))
    notes: str | None = None


class ProductBatchResponse(ProductBatchCreate):
    """Product batch API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    remaining_quantity: int
    is_active: bool
    created_at: datetime


class SerialNumberCreate(BaseModel):
    """Payload to register a serialized unit."""

    product_id: int
    warehouse_id: int | None = None
    batch_id: int | None = None
    serial_number: str = Field(min_length=2, max_length=100)
    warranty_expiry: date | None = None
    notes: str | None = None


class SerialNumberResponse(SerialNumberCreate):
    """Serial number API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    created_at: datetime
