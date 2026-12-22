"""Unit tests for intelligence engines, automation scanners, rate limiter, and barcodes."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.rate_limiter import SlidingWindowRateLimiter
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Product, ProductBatch, Warehouse
from stockmaster.services.automation.credit_control import CreditControlService
from stockmaster.services.automation.fefo_allocator import FEFOAllocator
from stockmaster.services.automation.health_scanner import InventoryHealthScanner
from stockmaster.services.intelligence.abc_xyz import ABCXYZAnalyzer
from stockmaster.services.intelligence.aging_analyzer import InventoryAgingAnalyzer
from stockmaster.services.intelligence.eoq_rop import EOQOptimizer
from stockmaster.services.intelligence.holtwinters import holt_double_exponential_smoothing
from stockmaster.utils.barcode_generator import (
    generate_barcode_label_sheet_pdf,
    generate_code128_svg,
)


def test_abc_xyz_and_aging_and_eoq(db_session: Session) -> None:
    """Verify ABC/XYZ matrix, aging buckets, and EOQ/ROP calculations."""
    seed_sample_data(db_session)

    abc = ABCXYZAnalyzer(db_session).analyze(lookback_days=90)
    assert len(abc["items"]) == 10
    assert abc["total_consumption_value"] >= 0

    aging = InventoryAgingAnalyzer(db_session).analyze()
    assert len(aging["buckets"]) == 5
    assert aging["total_aged_value"] > 0

    prod = db_session.query(Product).first()
    assert prod is not None
    eoq = EOQOptimizer(db_session).calculate_for_product(
        prod.id,
        annual_demand=1200.0,
        ordering_cost=50.0,
        holding_cost_rate=0.20,
        service_level="95%",
    )
    assert eoq["optimal_eoq"] > 0
    assert eoq["recommended_rop"] >= eoq["safety_stock"]


def test_holtwinters_and_barcodes_and_rate_limiter() -> None:
    """Verify Holt-Winters smoothing, Code128 SVG/PDF barcodes, and sliding-window limiter."""
    hw = holt_double_exponential_smoothing([10.0, 12.0, 14.0, 16.0, 18.0, 20.0], horizon=5)
    assert len(hw.forecast) == 5
    assert hw.forecast[0] > 18.0

    svg = generate_code128_svg("SKU-EL-001")
    assert "<svg" in svg and "SKU-EL-001" in svg

    pdf = generate_barcode_label_sheet_pdf(
        [{"sku": "SKU-EL-001", "name": "Scanner Pro", "selling_price": 149.0}]
    )
    assert pdf.startswith(b"%PDF")

    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
    assert limiter.is_allowed("127.0.0.1")[0] is True
    assert limiter.is_allowed("127.0.0.1")[0] is True
    assert limiter.is_allowed("127.0.0.1")[0] is True
    assert limiter.is_allowed("127.0.0.1")[0] is False
    limiter.reset("127.0.0.1")
    assert limiter.is_allowed("127.0.0.1")[0] is True


def test_automation_health_scanner_fefo_and_credit(db_session: Session) -> None:
    """Verify health scanner alerts, FEFO batch allocation, and credit control."""
    seed_sample_data(db_session)
    scan = InventoryHealthScanner(db_session).run_full_scan(persist_notifications=True)
    assert scan["notifications_created"] >= 1

    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = db_session.query(Product).filter_by(is_perishable=True).first()
    assert prod is not None
    # Ensure a second later-expiring batch exists
    db_session.add(
        ProductBatch(
            product_id=prod.id,
            warehouse_id=wh.id,
            batch_number="LOT-LATER",
            expiry_date=date.today() + timedelta(days=90),
            initial_quantity=20,
            remaining_quantity=20,
            unit_cost=Decimal("10.00"),
        )
    )
    db_session.commit()

    allocs = FEFOAllocator(db_session).allocate(prod.id, wh.id, quantity=5, commit_deduction=False)
    assert len(allocs) >= 1
    assert allocs[0].allocated_quantity == 5

    ar_aging = CreditControlService(db_session).get_receivables_aging()
    assert "current" in ar_aging
