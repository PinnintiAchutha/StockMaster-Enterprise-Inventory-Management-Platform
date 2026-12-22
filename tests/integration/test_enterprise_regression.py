"""Regression tests verifying cross-module invariants across valuation, transfers, reservations, and finance."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Product, User, Warehouse
from stockmaster.schemas.finance_activity import FinancialReconciliationRequest
from stockmaster.schemas.fulfillment import StockReservationCreate
from stockmaster.schemas.valuation import CostLayerCreate
from stockmaster.services.compliance_service import ComplianceDiagnosticsService
from stockmaster.services.employee_activity_service import EmployeeActivityService
from stockmaster.services.financial_reconciliation_service import FinancialReconciliationService
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.reservation_service import ReservationService
from stockmaster.services.valuation_engine import AdvancedValuationEngine


def test_cross_module_enterprise_regression(db_session: Session) -> None:
    """Verify seeded data + reservations + cost layers + financial recon + compliance audit remain consistent."""
    seed_sample_data(db_session)
    admin = db_session.query(User).filter_by(username="admin").one()
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = db_session.query(Product).first()
    assert prod is not None

    # Ensure sufficient stock for reservation
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh.id,
        quantity_delta=25,
        movement_type=StockMovementType.PURCHASE_RECEIPT,
        unit_cost=prod.purchase_price,
    )
    db_session.commit()

    res = ReservationService(db_session).create_reservation(
        StockReservationCreate(product_id=prod.id, warehouse_id=wh.id, quantity=5, priority="urgent"),
        actor=admin,
    )
    assert res.status == "active"

    eng = AdvancedValuationEngine(db_session)
    eng.add_cost_layer(
        CostLayerCreate(
            product_id=prod.id,
            warehouse_id=wh.id,
            quantity=25,
            base_unit_cost=prod.purchase_price,
            total_landed_charges=Decimal("25.00"),
        )
    )
    val = eng.compute_product_valuation(prod.id, warehouse_id=wh.id)
    assert val["fifo_value"] > Decimal("0.00")

    fin_run = FinancialReconciliationService(db_session).run_reconciliation(
        FinancialReconciliationRequest(
            period_start=date.today() - timedelta(days=30),
            period_end=date.today(),
        ),
        actor=admin,
    )
    assert fin_run.status == "balanced"

    audit = ComplianceDiagnosticsService(db_session).run_integrity_audit()
    assert audit["status"] == "PASS"

    act = EmployeeActivityService(db_session).get_activity_summary(lookback_days=30)
    assert len(act) >= 1
