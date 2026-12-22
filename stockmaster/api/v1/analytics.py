"""Enterprise analytics, forecasting, valuation, and dashboard KPI endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.schemas.analytics import (
    DashboardKPIs,
    ProductForecastResponse,
    ProductProfitabilityItem,
    ReorderSuggestionItem,
    SupplierPerformanceItem,
    ValuationSummaryItem,
)
from stockmaster.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Analytics & Forecasting"])


@router.get("/kpis", response_model=DashboardKPIs)
def get_dashboard_kpis(
    warehouse_id: int | None = None,
    category_id: int | None = None,
    _actor: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> DashboardKPIs:
    """Return real-time enterprise dashboard KPIs."""
    return AnalyticsService(db).get_dashboard_kpis(
        warehouse_id=warehouse_id, category_id=category_id
    )


@router.get("/reorder-suggestions", response_model=list[ReorderSuggestionItem])
def get_reorder_suggestions(
    warehouse_id: int | None = None,
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[ReorderSuggestionItem]:
    """Return automatic reorder suggestions for low/out-of-stock products."""
    return AnalyticsService(db).get_reorder_suggestions(warehouse_id=warehouse_id)


@router.get("/dead-stock")
def get_dead_stock(
    days: int | None = Query(None, ge=1, le=730),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Identify dead stock products with zero recent sales."""
    return AnalyticsService(db).get_dead_stock_products(days=days)


@router.get("/forecast/{product_id}", response_model=ProductForecastResponse)
def forecast_product_demand(
    product_id: int,
    lookback_days: int = Query(60, ge=7, le=365),
    horizon_days: int = Query(14, ge=1, le=90),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> ProductForecastResponse:
    """Compute local demand forecast and safety stock for a product."""
    return AnalyticsService(db).forecast_product_demand(
        product_id, lookback_days=lookback_days, horizon_days=horizon_days
    )


@router.get("/profitability", response_model=list[ProductProfitabilityItem])
def get_product_profitability(
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[ProductProfitabilityItem]:
    """Return product profitability, gross margin, and velocity classification."""
    return AnalyticsService(db).get_product_profitability()


@router.get("/supplier-performance", response_model=list[SupplierPerformanceItem])
def get_supplier_performance(
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[SupplierPerformanceItem]:
    """Return supplier on-time delivery and spend metrics."""
    return AnalyticsService(db).get_supplier_performance()


@router.get("/valuation", response_model=list[ValuationSummaryItem])
def get_valuation_comparison(
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> list[ValuationSummaryItem]:
    """Compare FIFO vs Weighted Average inventory valuation."""
    return AnalyticsService(db).get_valuation_comparison()


@router.get("/monthly-trends")
def get_monthly_trends(
    _actor: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return monthly sales revenue vs purchase spend trends."""
    return AnalyticsService(db).get_monthly_trends()


@router.get("/category-distribution")
def get_category_distribution(
    _actor: User = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return inventory distribution by product category."""
    return AnalyticsService(db).get_category_distribution()
