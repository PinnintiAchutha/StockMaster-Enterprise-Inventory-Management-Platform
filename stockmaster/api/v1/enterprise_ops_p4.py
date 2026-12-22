"""Enterprise Operations P4 API: Territories, Commissions, Alert Rules & Slotting."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.sales_commission import (
    AlertRuleDefinition,
    SalesCommissionLedger,
    SalesCommissionRule,
    SalesTerritory,
)
from stockmaster.models.user import User
from stockmaster.schemas.enterprise_ops_p4 import (
    AlertEvaluationResult,
    AlertRuleCreate,
    AlertRuleResponse,
    CommissionCalculateInput,
    CommissionLedgerResponse,
    CommissionRuleCreate,
    CommissionRuleResponse,
    PickPathPlan,
    SlottingRecommendation,
    TerritoryCreate,
    TerritoryResponse,
)
from stockmaster.services.alert_slotting_service import (
    LocalAlertRuleEngine,
    WarehouseSlottingOptimizer,
)
from stockmaster.services.sales_commission_service import SalesTerritoryCommissionService

router = APIRouter(prefix="/enterprise-ops", tags=["Sales Commissions, Alert Rules & Slotting"])


@router.get("/territories", response_model=list[TerritoryResponse])
def list_territories(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[TerritoryResponse]:
    """List all sales territories."""
    return [TerritoryResponse.model_validate(t) for t in db.scalars(select(SalesTerritory)).all()]


@router.post("/territories", response_model=TerritoryResponse, status_code=201)
def create_territory(
    payload: TerritoryCreate,
    _actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> TerritoryResponse:
    """Create a sales territory."""
    territory = SalesTerritoryCommissionService(db).create_territory(payload)
    db.commit()
    return TerritoryResponse.model_validate(territory)


@router.get("/commission-rules", response_model=list[CommissionRuleResponse])
def list_commission_rules(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[CommissionRuleResponse]:
    """List sales commission rules."""
    return [
        CommissionRuleResponse.model_validate(r) for r in db.scalars(select(SalesCommissionRule)).all()
    ]


@router.post("/commission-rules", response_model=CommissionRuleResponse, status_code=201)
def create_commission_rule(
    payload: CommissionRuleCreate,
    _actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> CommissionRuleResponse:
    """Create a tiered sales commission rule."""
    rule = SalesTerritoryCommissionService(db).create_commission_rule(payload)
    db.commit()
    return CommissionRuleResponse.model_validate(rule)


@router.post("/commissions/accrue", response_model=CommissionLedgerResponse, status_code=201)
def accrue_commission(
    payload: CommissionCalculateInput,
    _actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> CommissionLedgerResponse:
    """Accrue sales commission for a sales order."""
    entry = SalesTerritoryCommissionService(db).accrue_commission(payload)
    db.commit()
    return CommissionLedgerResponse.model_validate(entry)


@router.post("/commissions/{ledger_id}/approve", response_model=CommissionLedgerResponse)
def approve_commission(
    ledger_id: int,
    _actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> CommissionLedgerResponse:
    """Approve an accrued commission ledger entry."""
    entry = SalesTerritoryCommissionService(db).approve_commission(ledger_id)
    db.commit()
    return CommissionLedgerResponse.model_validate(entry)


@router.get("/commissions/ledger", response_model=list[CommissionLedgerResponse])
def list_commission_ledger(
    rep_username: str | None = Query(default=None),
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[CommissionLedgerResponse]:
    """List commission ledger entries."""
    stmt = select(SalesCommissionLedger).order_by(SalesCommissionLedger.id.desc())
    if rep_username:
        stmt = stmt.where(SalesCommissionLedger.rep_username == rep_username)
    return [CommissionLedgerResponse.model_validate(e) for e in db.scalars(stmt).all()]


@router.get("/alert-rules", response_model=list[AlertRuleResponse])
def list_alert_rules(
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> list[AlertRuleResponse]:
    """List local alert rule definitions."""
    return [
        AlertRuleResponse.model_validate(r) for r in db.scalars(select(AlertRuleDefinition)).all()
    ]


@router.post("/alert-rules", response_model=AlertRuleResponse, status_code=201)
def create_alert_rule(
    payload: AlertRuleCreate,
    _actor: User = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> AlertRuleResponse:
    """Create a local threshold alert rule."""
    rule = LocalAlertRuleEngine(db).create_rule(payload)
    db.commit()
    return AlertRuleResponse.model_validate(rule)


@router.post("/alert-rules/evaluate", response_model=list[AlertEvaluationResult])
def evaluate_alert_rules(
    metrics: dict[str, Decimal],
    emit_notifications: bool = Query(default=True),
    _actor: User = Depends(require_permission("inventory:write")),
    db: Session = Depends(get_db),
) -> list[AlertEvaluationResult]:
    """Evaluate active alert rules against supplied operational metrics."""
    res = LocalAlertRuleEngine(db).evaluate_metrics(metrics, emit_notifications=emit_notifications)
    db.commit()
    return res


@router.get("/warehouses/{warehouse_id}/slotting", response_model=list[SlottingRecommendation])
def get_slotting_recommendations(
    warehouse_id: int,
    lookback_days: int = Query(default=30, ge=1, le=365),
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[SlottingRecommendation]:
    """Recommend bin slotting assignments for warehouse products."""
    return WarehouseSlottingOptimizer(db).recommend_slotting(warehouse_id, lookback_days=lookback_days)


@router.post("/warehouses/{warehouse_id}/pick-path", response_model=PickPathPlan)
def optimize_warehouse_pick_path(
    warehouse_id: int,
    bin_codes: list[str],
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> PickPathPlan:
    """Compute an optimized Manhattan-distance pick path across bins."""
    return WarehouseSlottingOptimizer(db).optimize_pick_path(warehouse_id, bin_codes)
