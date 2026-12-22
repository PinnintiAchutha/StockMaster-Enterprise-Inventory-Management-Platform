"""Unit tests for AdvancedValuationEngine, ShelfLifeService, and SerialLifecycleService."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import InsufficientStockError
from stockmaster.models import Product, ProductBatch, SerialNumber, Warehouse
from stockmaster.schemas.valuation import CostLayerCreate, QuarantineCreate, SerialEventCreate
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.serial_lifecycle_service import SerialLifecycleService
from stockmaster.services.shelf_life_service import ShelfLifeService
from stockmaster.services.valuation_engine import AdvancedValuationEngine


def test_advanced_valuation_layers_and_gmroi(db_session: Session) -> None:
    """Verify landed cost layer creation, FIFO/LIFO consumption, and GMROI snapshot."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = Product(sku="SKU-VAL-01", name="Valuated Item", purchase_price=Decimal("20.00"), selling_price=Decimal("50.00"))
    db_session.add(prod)
    db_session.commit()

    eng = AdvancedValuationEngine(db_session)
    l1 = eng.add_cost_layer(
        CostLayerCreate(
            product_id=prod.id,
            warehouse_id=wh.id,
            layer_date=date.today() - timedelta(days=10),
            quantity=10,
            base_unit_cost=Decimal("20.00"),
            total_landed_charges=Decimal("20.00"),
        )
    )
    assert l1.effective_unit_cost == Decimal("22.0000")

    eng.add_cost_layer(
        CostLayerCreate(
            product_id=prod.id,
            warehouse_id=wh.id,
            layer_date=date.today(),
            quantity=10,
            base_unit_cost=Decimal("30.00"),
            total_landed_charges=Decimal("0.00"),
        )
    )

    fifo_cogs = eng.consume_layers(prod.id, wh.id, 12, method="fifo")
    assert fifo_cogs == Decimal("280.00")

    with pytest.raises(InsufficientStockError):
        eng.consume_layers(prod.id, wh.id, 20, method="lifo")

    snap = eng.create_snapshot(prod.id, warehouse_id=wh.id)
    assert snap.total_quantity == 8
    assert snap.fifo_value == Decimal("240.00")


def test_shelf_life_quarantine_and_serial_lifecycle(db_session: Session) -> None:
    """Verify shelf-life %, batch quarantine release/write-off, and serial lifecycle history."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = Product(sku="SKU-SL-01", name="Perishable Serial Item", purchase_price=Decimal("10.00"), selling_price=Decimal("25.00"))
    db_session.add(prod)
    db_session.flush()

    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=20, movement_type=StockMovementType.INITIAL_STOCK
    )
    batch = ProductBatch(
        product_id=prod.id,
        warehouse_id=wh.id,
        batch_number="LOT-SL-1",
        manufacturing_date=date.today() - timedelta(days=50),
        expiry_date=date.today() + timedelta(days=10),
        initial_quantity=20,
        remaining_quantity=20,
        unit_cost=Decimal("10.00"),
    )
    serial = SerialNumber(
        product_id=prod.id,
        warehouse_id=wh.id,
        serial_number="SN-SL-0001",
        warranty_expiry=date.today() + timedelta(days=365),
    )
    db_session.add_all([batch, serial])
    db_session.commit()

    sl_svc = ShelfLifeService(db_session)
    rep = sl_svc.get_shelf_life_report()
    assert len(rep) >= 1 and rep[0]["status"] == "critical"

    q1 = sl_svc.quarantine_batch(QuarantineCreate(batch_id=batch.id, quantity=5, reason="Inspection"))
    sl_svc.resolve_quarantine(q1.id, action="release")
    db_session.refresh(batch)
    assert batch.remaining_quantity == 20

    q2 = sl_svc.quarantine_batch(QuarantineCreate(batch_id=batch.id, quantity=4, reason="Damaged seal"))
    sl_svc.resolve_quarantine(q2.id, action="write_off")
    assert InventoryService(db_session).inv_repo.get_total_on_hand(prod.id) == 16

    ser_svc = SerialLifecycleService(db_session)
    ser_svc.record_event(serial.id, SerialEventCreate(event_type="received", warehouse_id=wh.id))
    ser_svc.record_event(serial.id, SerialEventCreate(event_type="sold", reference_number="SO-100"))
    hist = ser_svc.get_history(serial.id)
    assert hist["status"] == "sold"
    assert hist["warranty_active"] is True
    assert len(hist["events"]) == 2
