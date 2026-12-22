"""Advanced Valuation, Shelf-Life Quarantine, and Serial Lifecycle API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.schemas.valuation import (
    CostLayerCreate,
    CostLayerResponse,
    QuarantineCreate,
    QuarantineResponse,
    SerialEventCreate,
    SerialEventResponse,
    ValuationSnapshotResponse,
)
from stockmaster.services.serial_lifecycle_service import SerialLifecycleService
from stockmaster.services.shelf_life_service import ShelfLifeService
from stockmaster.services.valuation_engine import AdvancedValuationEngine

router = APIRouter(prefix="/valuation", tags=["Valuation, Shelf-Life & Serials"])


@router.post("/cost-layers", response_model=CostLayerResponse, status_code=201)
def add_cost_layer(
    payload: CostLayerCreate,
    _actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> CostLayerResponse:
    """Record a new FIFO/LIFO inventory cost layer with landed cost allocation."""
    return CostLayerResponse.model_validate(AdvancedValuationEngine(db).add_cost_layer(payload))


@router.get("/products/{product_id}")
def get_product_valuation(
    product_id: int,
    warehouse_id: int | None = None,
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Compare FIFO, LIFO, and WAC valuation and compute GMROI for a product."""
    return AdvancedValuationEngine(db).compute_product_valuation(product_id, warehouse_id=warehouse_id)


@router.post("/products/{product_id}/snapshot", response_model=ValuationSnapshotResponse, status_code=201)
def create_valuation_snapshot(
    product_id: int,
    warehouse_id: int | None = None,
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> ValuationSnapshotResponse:
    """Persist a point-in-time valuation snapshot."""
    return ValuationSnapshotResponse.model_validate(
        AdvancedValuationEngine(db).create_snapshot(product_id, warehouse_id=warehouse_id)
    )


@router.get("/shelf-life")
def get_shelf_life_report(
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return remaining shelf-life percentage for all active perishable batches."""
    return ShelfLifeService(db).get_shelf_life_report()


@router.post("/quarantine", response_model=QuarantineResponse, status_code=201)
def quarantine_batch(
    payload: QuarantineCreate,
    actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> QuarantineResponse:
    """Place batch units into quarantine hold."""
    return QuarantineResponse.model_validate(ShelfLifeService(db).quarantine_batch(payload, actor=actor))


@router.post("/quarantine/{quarantine_id}/resolve", response_model=QuarantineResponse)
def resolve_quarantine(
    quarantine_id: int,
    action: str = Query(..., pattern="^(release|write_off)$"),
    notes: str | None = None,
    actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> QuarantineResponse:
    """Release quarantined stock or write it off as damage/loss."""
    return QuarantineResponse.model_validate(
        ShelfLifeService(db).resolve_quarantine(quarantine_id, action=action, notes=notes, actor=actor)
    )


@router.post("/serials/{serial_id}/events", response_model=SerialEventResponse, status_code=201)
def record_serial_event(
    serial_id: int,
    payload: SerialEventCreate,
    _actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> SerialEventResponse:
    """Record a lifecycle event for a serialized inventory item."""
    return SerialEventResponse.model_validate(
        SerialLifecycleService(db).record_event(serial_id, payload)
    )


@router.get("/serials/{serial_id}/history")
def get_serial_history(
    serial_id: int,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get full lifecycle history and warranty status of a serialized item."""
    return SerialLifecycleService(db).get_history(serial_id)
