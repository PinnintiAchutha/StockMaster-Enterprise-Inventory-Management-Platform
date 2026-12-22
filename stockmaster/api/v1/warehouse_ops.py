"""Advanced Warehouse Operations API: In-Transit Transfers, Auto-Rebalance, and Blind Counts."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.schemas.inventory import StockTransferResponse
from stockmaster.services.landed_cost_service import LandedCostService
from stockmaster.services.putaway_rules_service import PutawayRuleEngine
from stockmaster.services.reconciliation_engine import ReconciliationEngine
from stockmaster.services.transfer_workflow_service import AdvancedTransferService

router = APIRouter(prefix="/warehouse-ops", tags=["Advanced Warehouse Operations"])


@router.post("/transfers/{transfer_id}/dispatch-in-transit", response_model=StockTransferResponse)
def dispatch_transfer_in_transit(
    transfer_id: int,
    actor: User = Depends(require_permission("transfers:approve")),
    db: Session = Depends(get_db),
) -> StockTransferResponse:
    """Dispatch an approved transfer into in-transit state."""
    return StockTransferResponse.model_validate(
        AdvancedTransferService(db).dispatch_in_transit(transfer_id, actor=actor)
    )


@router.post("/transfers/{transfer_id}/receive-partial", response_model=StockTransferResponse)
def receive_transfer_partial(
    transfer_id: int,
    product_id: int = Query(...),
    received_good_qty: int = Query(..., ge=0),
    damaged_qty: int = Query(0, ge=0),
    actor: User = Depends(require_permission("transfers:approve")),
    db: Session = Depends(get_db),
) -> StockTransferResponse:
    """Receive partial or damaged units from an in-transit transfer."""
    return StockTransferResponse.model_validate(
        AdvancedTransferService(db).receive_partial_or_damaged(
            transfer_id,
            product_id=product_id,
            received_good_qty=received_good_qty,
            damaged_qty=damaged_qty,
            actor=actor,
        )
    )


@router.post("/transfers/auto-rebalance")
def auto_rebalance_warehouses(
    max_transfers: int = Query(5, ge=1, le=25),
    actor: User = Depends(require_permission("transfers:write")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Auto-create inter-warehouse transfers from multi-echelon rebalancing recommendations."""
    return AdvancedTransferService(db).execute_auto_rebalance(max_transfers=max_transfers, actor=actor)


@router.post("/reconciliations/blind-count")
def submit_blind_count(
    warehouse_id: int = Query(...),
    product_id: int = Query(...),
    counted_quantity: int = Query(..., ge=0),
    tolerance_percent: float = Query(2.0, ge=0.0, le=50.0),
    actor: User = Depends(require_permission("inventory:reconcile")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Evaluate a blind cycle count against variance tolerance."""
    return ReconciliationEngine(db).evaluate_blind_count(
        warehouse_id=warehouse_id,
        product_id=product_id,
        counted_quantity=counted_quantity,
        tolerance_percent=tolerance_percent,
        actor=actor,
    )


@router.get("/putaway/recommend")
def recommend_putaway_bin(
    warehouse_id: int = Query(...),
    product_id: int = Query(...),
    quantity: int = Query(..., gt=0),
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Recommend optimal storage zone & bin for incoming product stock."""
    return PutawayRuleEngine(db).recommend_bin(
        warehouse_id=warehouse_id,
        product_id=product_id,
        quantity=quantity,
    )


@router.post("/purchases/{po_id}/landed-cost")
def allocate_po_landed_cost(
    po_id: int,
    freight_cost: Decimal = Query(Decimal("0.00"), ge=Decimal("0")),
    customs_duty: Decimal = Query(Decimal("0.00"), ge=Decimal("0")),
    insurance_cost: Decimal = Query(Decimal("0.00"), ge=Decimal("0")),
    method: str = Query("by_value", pattern="^(by_value|by_quantity)$"),
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Allocate freight, customs, and insurance charges across PO items."""
    return LandedCostService(db).allocate_to_purchase_order(
        po_id,
        freight_cost=freight_cost,
        customs_duty=customs_duty,
        insurance_cost=insurance_cost,
        method=method,
    )
