"""Fulfillment API endpoints: Stock Reservations, Backorders, and Bin Allocation."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.fulfillment import Backorder, BinInventory, StockReservation
from stockmaster.models.user import User
from stockmaster.schemas.fulfillment import (
    BackorderCreate,
    BackorderResponse,
    BinInventoryResponse,
    BinMoveRequest,
    BinPutawayRequest,
    StockReservationCreate,
    StockReservationResponse,
)
from stockmaster.services.backorder_service import BackorderService
from stockmaster.services.bin_allocator import BinAllocatorService
from stockmaster.services.reservation_service import ReservationService

router = APIRouter(prefix="/fulfillment", tags=["Reservations, Backorders & Bins"])


@router.get("/reservations", response_model=list[StockReservationResponse])
def list_reservations(
    status: str | None = None,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> list[StockReservationResponse]:
    """List stock reservations."""
    stmt = select(StockReservation).order_by(StockReservation.id.desc())
    if status:
        stmt = stmt.where(StockReservation.status == status)
    return [StockReservationResponse.model_validate(r) for r in db.execute(stmt).scalars().all()]


@router.post("/reservations", response_model=StockReservationResponse, status_code=201)
def create_reservation(
    payload: StockReservationCreate,
    actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> StockReservationResponse:
    """Create a stock reservation."""
    return StockReservationResponse.model_validate(
        ReservationService(db).create_reservation(payload, actor=actor)
    )


@router.post("/reservations/{reservation_id}/release", response_model=StockReservationResponse)
def release_reservation(
    reservation_id: int,
    _actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> StockReservationResponse:
    """Release an active reservation."""
    return StockReservationResponse.model_validate(
        ReservationService(db).release_reservation(reservation_id)
    )


@router.post("/reservations/{reservation_id}/fulfill", response_model=StockReservationResponse)
def fulfill_reservation(
    reservation_id: int,
    _actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> StockReservationResponse:
    """Fulfill an active reservation."""
    return StockReservationResponse.model_validate(
        ReservationService(db).fulfill_reservation(reservation_id)
    )


@router.post("/reservations/expire-stale")
def expire_stale_reservations(
    _actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Expire all reservations past their TTL."""
    return {"expired_count": ReservationService(db).expire_stale_reservations()}


@router.get("/backorders", response_model=list[BackorderResponse])
def list_backorders(
    status: str | None = None,
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[BackorderResponse]:
    """List customer backorders."""
    stmt = select(Backorder).order_by(Backorder.id.desc())
    if status:
        stmt = stmt.where(Backorder.status == status)
    return [BackorderResponse.model_validate(b) for b in db.execute(stmt).scalars().all()]


@router.post("/backorders", response_model=BackorderResponse, status_code=201)
def create_backorder(
    payload: BackorderCreate,
    actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> BackorderResponse:
    """Register a customer backorder."""
    return BackorderResponse.model_validate(BackorderService(db).create_backorder(payload, actor=actor))


@router.post("/backorders/allocate")
def allocate_backorders(
    product_id: int = Query(...),
    warehouse_id: int = Query(...),
    _actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Allocate available stock to open backorders."""
    return BackorderService(db).allocate_available_stock(product_id, warehouse_id)


@router.post("/backorders/{backorder_id}/cancel", response_model=BackorderResponse)
def cancel_backorder(
    backorder_id: int,
    _actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> BackorderResponse:
    """Cancel an open backorder."""
    return BackorderResponse.model_validate(BackorderService(db).cancel_backorder(backorder_id))


@router.post("/bins/putaway", response_model=BinInventoryResponse, status_code=201)
def bin_putaway(
    payload: BinPutawayRequest,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> BinInventoryResponse:
    """Put away stock into a specific warehouse bin."""
    return BinInventoryResponse.model_validate(BinAllocatorService(db).putaway(payload))


@router.get("/bins/pick-plan")
def bin_pick_plan(
    warehouse_id: int = Query(...),
    product_id: int = Query(...),
    quantity: int = Query(..., gt=0),
    commit_pick: bool = False,
    _actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Generate a multi-bin picking plan."""
    return BinAllocatorService(db).generate_pick_plan(
        warehouse_id, product_id, quantity, commit_pick=commit_pick
    )


@router.post("/bins/move")
def bin_move(
    payload: BinMoveRequest,
    _actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Move stock between two warehouse bins."""
    return BinAllocatorService(db).move_between_bins(payload)


@router.get("/bins/balances", response_model=list[BinInventoryResponse])
def list_bin_balances(
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[BinInventoryResponse]:
    """List all bin-level inventory balances."""
    return [
        BinInventoryResponse.model_validate(b)
        for b in db.execute(select(BinInventory)).scalars().all()
    ]
