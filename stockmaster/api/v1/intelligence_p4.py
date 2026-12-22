"""Phase 4 Inventory Intelligence API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.services.intelligence.lead_time_forecaster import (
    DeadStockDispositionEngine,
    LeadTimeForecaster,
)
from stockmaster.services.intelligence.risk_stockout import PredictiveStockoutEngine
from stockmaster.services.intelligence.turnover_optimizer import InventoryTurnoverAnalyzer

router = APIRouter(prefix="/intelligence-pro", tags=["Advanced Inventory Intelligence"])


@router.get("/stockout-risk")
def get_stockout_risk(
    lookback_days: int = Query(60, ge=7, le=365),
    warehouse_id: int | None = None,
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return predictive stockout probability, days-to-stockout, and dynamic ROP."""
    return PredictiveStockoutEngine(db).analyze_stockout_risk(
        lookback_days=lookback_days, warehouse_id=warehouse_id
    )


@router.get("/turnover")
def get_inventory_turnover(
    period_days: int = Query(365, ge=30, le=730),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return SKU-level inventory turnover ratios and Days Inventory Outstanding."""
    return InventoryTurnoverAnalyzer(db).analyze(period_days=period_days)


@router.get("/lead-time-forecast/{supplier_id}")
def forecast_supplier_lead_time(
    supplier_id: int,
    alpha: float = Query(0.4, gt=0.0, lt=1.0),
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Forecast supplier delivery lead time and recommended safety buffer days."""
    return LeadTimeForecaster(db).forecast_supplier(supplier_id, alpha=alpha)


@router.get("/dead-stock-disposition")
def get_dead_stock_disposition(
    days: int = Query(90, ge=7, le=730),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate actionable recovery and liquidation plan for dead stock."""
    return DeadStockDispositionEngine(db).generate_disposition_plan(days=days)
