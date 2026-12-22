"""Warehouse, Zone, and Bin Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class WarehouseBase(BaseModel):
    """Shared warehouse attributes."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    branch_id: int | None = None
    manager_id: int | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    phone: str | None = None
    total_capacity_units: int = Field(default=100000, ge=1)
    total_area_sqft: Decimal | None = Field(default=None, ge=Decimal("0"))
    is_default: bool = False


class WarehouseCreate(WarehouseBase):
    """Payload to create a warehouse."""


class WarehouseUpdate(BaseModel):
    """Payload to update a warehouse."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    branch_id: int | None = None
    manager_id: int | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    phone: str | None = None
    total_capacity_units: int | None = Field(default=None, ge=1)
    total_area_sqft: Decimal | None = Field(default=None, ge=Decimal("0"))
    is_default: bool | None = None
    is_active: bool | None = None


class WarehouseResponse(WarehouseBase):
    """Warehouse API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class WarehouseZoneCreate(BaseModel):
    """Payload to create a warehouse zone."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    zone_type: str = Field(default="standard", max_length=40)
    capacity_units: int = Field(default=10000, ge=1)


class WarehouseZoneResponse(WarehouseZoneCreate):
    """Warehouse zone response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    warehouse_id: int
    is_active: bool


class WarehouseBinCreate(BaseModel):
    """Payload to create a storage bin inside a zone."""

    code: str = Field(min_length=2, max_length=32)
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    capacity_units: int = Field(default=1000, ge=1)


class WarehouseBinResponse(WarehouseBinCreate):
    """Warehouse bin response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    zone_id: int
    is_active: bool
