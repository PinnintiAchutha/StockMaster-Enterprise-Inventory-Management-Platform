"""Intelligence, Automation, EOQ, ABC/XYZ, Aging, and Barcode Label endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.services.automation.credit_control import CreditControlService
from stockmaster.services.automation.health_scanner import InventoryHealthScanner
from stockmaster.services.intelligence.abc_xyz import ABCXYZAnalyzer
from stockmaster.services.intelligence.aging_analyzer import InventoryAgingAnalyzer
from stockmaster.services.intelligence.eoq_rop import EOQOptimizer
from stockmaster.services.intelligence.holtwinters import holt_double_exponential_smoothing
from stockmaster.utils.barcode_generator import (
    generate_barcode_label_sheet_pdf,
    generate_code128_svg,
)

router = APIRouter(prefix="/intelligence", tags=["Intelligence & Automation"])


@router.get("/abc-xyz")
def get_abc_xyz_matrix(
    lookback_days: int = Query(90, ge=7, le=365),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run ABC/XYZ Pareto and demand variability classification."""
    return ABCXYZAnalyzer(db).analyze(lookback_days=lookback_days)


@router.get("/eoq/{product_id}")
def calculate_eoq_rop(
    product_id: int,
    annual_demand: float = Query(500.0, gt=0),
    ordering_cost: float = Query(50.0, ge=0),
    holding_cost_rate: float = Query(0.20, gt=0, le=1.0),
    service_level: str = Query("95%"),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Calculate optimal Economic Order Quantity and Reorder Point for a product."""
    return EOQOptimizer(db).calculate_for_product(
        product_id,
        annual_demand=annual_demand,
        ordering_cost=ordering_cost,
        holding_cost_rate=holding_cost_rate,
        service_level=service_level,
    )


@router.get("/aging")
def get_inventory_aging(
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return inventory aging buckets and slow-moving value-at-risk."""
    return InventoryAgingAnalyzer(db).analyze()


@router.post("/health-scan")
def run_inventory_health_scan(
    persist_notifications: bool = True,
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run automated inventory health scanner for low stock, expiry, and overdue invoices."""
    return InventoryHealthScanner(db).run_full_scan(persist_notifications=persist_notifications)


@router.get("/receivables-aging")
def get_receivables_aging(
    _actor: User = Depends(require_permission("invoices:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return accounts receivable aging buckets."""
    return CreditControlService(db).get_receivables_aging()


@router.get("/barcode-svg/{sku}")
def get_barcode_svg(
    sku: str,
    _actor: User = Depends(require_permission("products:read")),
) -> Response:
    """Render a local Code128-B SVG barcode for any SKU."""
    svg = generate_code128_svg(sku)
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/barcode-labels/pdf")
def download_barcode_labels_pdf(
    _actor: User = Depends(require_permission("products:read")),
    db: Session = Depends(get_db),
) -> Response:
    """Generate a printable PDF sheet of Code128 barcode labels for all active products."""
    products = ProductRepository(db).list_all()
    labels = [
        {"sku": p.sku, "name": p.name, "selling_price": float(p.selling_price)}
        for p in products
    ]
    pdf_bytes = generate_barcode_label_sheet_pdf(labels)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=stockmaster_barcode_labels.pdf"},
    )


@router.post("/forecast/holt-winters")
def run_holt_winters_forecast(
    series: list[float],
    alpha: float = Query(0.35, gt=0.0, lt=1.0),
    beta: float = Query(0.15, gt=0.0, lt=1.0),
    horizon: int = Query(14, ge=1, le=90),
    _actor: User = Depends(require_permission("analytics:read")),
) -> dict[str, Any]:
    """Run local Holt-Winters double exponential smoothing on a demand series."""
    res = holt_double_exponential_smoothing(series, alpha=alpha, beta=beta, horizon=horizon)
    return {
        "fitted": res.fitted,
        "forecast": res.forecast,
        "mape": res.mape,
        "rmse": res.rmse,
        "level": res.level,
        "trend": res.trend,
    }
