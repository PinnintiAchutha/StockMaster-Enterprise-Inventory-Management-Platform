"""Unit tests for InventoryService: movements, adjustments, reconciliations, transfers, batches, FIFO."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.constants import AdjustmentReason, StockMovementType, TransferStatus
from stockmaster.core.exceptions import BusinessRuleError, InsufficientStockError
from stockmaster.models import Product, Warehouse
from stockmaster.schemas.inventory import (
    ProductBatchCreate,
    SerialNumberCreate,
    StockAdjustmentCreate,
    StockReconciliationCreate,
    StockTransferCreate,
    StockTransferItemCreate,
)
from stockmaster.services.inventory_service import InventoryService


def _setup_product_and_warehouses(db: Session) -> tuple[Product, Warehouse, Warehouse]:
    prod = Product(
        sku="SKU-INV-001",
        name="Inventory Test Scanner",
        purchase_price=Decimal("40.00"),
        selling_price=Decimal("75.00"),
        min_stock=10,
        max_stock=200,
    )
    wh1 = db.query(Warehouse).filter_by(code="WH-MAIN").one()
    wh2 = Warehouse(code="WH-SEC", name="Secondary Hub", total_capacity_units=50000)
    db.add_all([prod, wh2])
    db.commit()
    return prod, wh1, wh2


def test_stock_change_wac_and_insufficient_guard(db_session: Session) -> None:
    """Verify weighted average cost calculation and negative stock guard."""
    prod, wh1, _ = _setup_product_and_warehouses(db_session)
    svc = InventoryService(db_session)

    inv = svc.apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh1.id,
        quantity_delta=10,
        movement_type=StockMovementType.INITIAL_STOCK,
        unit_cost=Decimal("40.00"),
    )
    assert inv.quantity_on_hand == 10
    assert inv.average_cost == Decimal("40.00")

    inv = svc.apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh1.id,
        quantity_delta=10,
        movement_type=StockMovementType.PURCHASE_RECEIPT,
        unit_cost=Decimal("60.00"),
    )
    assert inv.quantity_on_hand == 20
    assert inv.average_cost == Decimal("50.00")

    with pytest.raises(InsufficientStockError):
        svc.apply_stock_change(
            product_id=prod.id,
            warehouse_id=wh1.id,
            quantity_delta=-25,
            movement_type=StockMovementType.SALES_DISPATCH,
        )


def test_adjustment_and_reconciliation(db_session: Session) -> None:
    """Verify audited stock adjustments and physical count reconciliation."""
    prod, wh1, _ = _setup_product_and_warehouses(db_session)
    svc = InventoryService(db_session)

    adj = svc.adjust_stock(
        StockAdjustmentCreate(
            product_id=prod.id,
            warehouse_id=wh1.id,
            reason=AdjustmentReason.FOUND_STOCK,
            quantity_delta=15,
            unit_cost=Decimal("40.00"),
            notes="Found pallet in aisle A",
        )
    )
    assert adj.quantity_after == 15

    recon = svc.reconcile_stock(
        StockReconciliationCreate(
            warehouse_id=wh1.id,
            product_id=prod.id,
            counted_quantity=12,
            notes="Cycle count variance",
        )
    )
    assert recon.system_quantity == 15
    assert recon.counted_quantity == 12
    assert recon.discrepancy == -3


def test_inter_warehouse_transfer_workflow(db_session: Session) -> None:
    """Verify transfer creation, approval, completion, and stock movement across warehouses."""
    prod, wh1, wh2 = _setup_product_and_warehouses(db_session)
    svc = InventoryService(db_session)
    svc.apply_stock_change(
        product_id=prod.id,
        warehouse_id=wh1.id,
        quantity_delta=50,
        movement_type=StockMovementType.INITIAL_STOCK,
        unit_cost=Decimal("40.00"),
    )
    db_session.commit()

    with pytest.raises(BusinessRuleError):
        svc.create_transfer(
            StockTransferCreate(
                source_warehouse_id=wh1.id,
                destination_warehouse_id=wh1.id,
                items=[StockTransferItemCreate(product_id=prod.id, quantity=5)],
            )
        )

    trf = svc.create_transfer(
        StockTransferCreate(
            source_warehouse_id=wh1.id,
            destination_warehouse_id=wh2.id,
            items=[StockTransferItemCreate(product_id=prod.id, quantity=20)],
            notes="Rebalance stock",
        )
    )
    assert trf.status == TransferStatus.PENDING.value

    trf = svc.approve_transfer(trf.id)
    assert trf.status == TransferStatus.APPROVED.value

    trf = svc.complete_transfer(trf.id)
    assert trf.status == TransferStatus.COMPLETED.value

    src_inv = svc.inv_repo.get_by_product_warehouse(prod.id, wh1.id)
    dst_inv = svc.inv_repo.get_by_product_warehouse(prod.id, wh2.id)
    assert src_inv is not None and src_inv.quantity_on_hand == 30
    assert dst_inv is not None and dst_inv.quantity_on_hand == 20


def test_batches_serials_and_fifo_valuation(db_session: Session) -> None:
    """Verify batch registration, serial tracking, and FIFO valuation calculation."""
    prod, wh1, _ = _setup_product_and_warehouses(db_session)
    svc = InventoryService(db_session)

    batch1 = svc.create_batch(
        ProductBatchCreate(
            product_id=prod.id,
            warehouse_id=wh1.id,
            batch_number="LOT-001",
            expiry_date=date.today() + timedelta(days=15),
            initial_quantity=10,
            unit_cost=Decimal("30.00"),
        )
    )
    svc.create_batch(
        ProductBatchCreate(
            product_id=prod.id,
            warehouse_id=wh1.id,
            batch_number="LOT-002",
            expiry_date=date.today() + timedelta(days=60),
            initial_quantity=10,
            unit_cost=Decimal("50.00"),
        )
    )

    fifo_val = svc.calculate_fifo_valuation(prod.id)
    assert fifo_val == Decimal("800.00")

    serial = svc.register_serial(
        SerialNumberCreate(
            product_id=prod.id,
            warehouse_id=wh1.id,
            batch_id=batch1.id,
            serial_number="SN-2026-0001",
        )
    )
    assert serial.status == "in_stock"
