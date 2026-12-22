"""Warehouse, Zone, Bin, and Utilization endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.warehouse_repo import (
    WarehouseBinRepository,
    WarehouseRepository,
    WarehouseZoneRepository,
)
from stockmaster.schemas.warehouse import (
    WarehouseBinCreate,
    WarehouseBinResponse,
    WarehouseCreate,
    WarehouseResponse,
    WarehouseUpdate,
    WarehouseZoneCreate,
    WarehouseZoneResponse,
)
from stockmaster.services.warehouse_service import WarehouseService

router = APIRouter(prefix="/warehouses", tags=["Warehouses"])


@router.get("", response_model=list[WarehouseResponse])
def list_warehouses(
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseResponse]:
    """List all active warehouses."""
    return [WarehouseResponse.model_validate(w) for w in WarehouseRepository(db).list_all()]


@router.get("/utilization")
def get_warehouse_utilization(
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return capacity utilization and stock value per warehouse."""
    return WarehouseService(db).get_utilization_report()


@router.post("", response_model=WarehouseResponse, status_code=201)
def create_warehouse(
    payload: WarehouseCreate,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    """Register a new warehouse."""
    return WarehouseResponse.model_validate(WarehouseService(db).create_warehouse(payload))


@router.patch("/{warehouse_id}", response_model=WarehouseResponse)
def update_warehouse(
    warehouse_id: int,
    payload: WarehouseUpdate,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    """Update warehouse details."""
    return WarehouseResponse.model_validate(
        WarehouseService(db).update_warehouse(warehouse_id, payload)
    )


@router.delete("/{warehouse_id}", status_code=204)
def delete_warehouse(
    warehouse_id: int,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> None:
    """Soft-delete an empty warehouse."""
    WarehouseService(db).delete_warehouse(warehouse_id)


@router.get("/{warehouse_id}/zones", response_model=list[WarehouseZoneResponse])
def list_zones(
    warehouse_id: int,
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseZoneResponse]:
    """List storage zones inside a warehouse."""
    return [
        WarehouseZoneResponse.model_validate(z)
        for z in WarehouseZoneRepository(db).list_by_warehouse(warehouse_id)
    ]


@router.post("/{warehouse_id}/zones", response_model=WarehouseZoneResponse, status_code=201)
def create_zone(
    warehouse_id: int,
    payload: WarehouseZoneCreate,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseZoneResponse:
    """Create a storage zone inside a warehouse."""
    return WarehouseZoneResponse.model_validate(
        WarehouseService(db).create_zone(warehouse_id, payload)
    )


@router.get("/zones/{zone_id}/bins", response_model=list[WarehouseBinResponse])
def list_bins(
    zone_id: int,
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseBinResponse]:
    """List storage bins inside a zone."""
    return [
        WarehouseBinResponse.model_validate(b) for b in WarehouseBinRepository(db).list_by_zone(zone_id)
    ]


@router.post("/zones/{zone_id}/bins", response_model=WarehouseBinResponse, status_code=201)
def create_bin(
    zone_id: int,
    payload: WarehouseBinCreate,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> WarehouseBinResponse:
    """Create a storage bin inside a zone."""
    return WarehouseBinResponse.model_validate(WarehouseService(db).create_bin(zone_id, payload))
