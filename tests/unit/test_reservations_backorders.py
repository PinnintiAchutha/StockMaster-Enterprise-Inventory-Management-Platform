"""Unit tests for ReservationService, BackorderService, and BinAllocatorService."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError, InsufficientStockError
from stockmaster.models import Customer, Product, Warehouse, WarehouseBin, WarehouseZone
from stockmaster.schemas.fulfillment import (
    BackorderCreate,
    BinMoveRequest,
    BinPutawayRequest,
    StockReservationCreate,
)
from stockmaster.services.backorder_service import BackorderService
from stockmaster.services.bin_allocator import BinAllocatorService
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.reservation_service import ReservationService


def test_reservations_and_ttl_expiry(db_session: Session) -> None:
    """Verify reservation creation, release, fulfill, and TTL expiration."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = Product(sku="SKU-RES-01", name="Reserved Item", purchase_price=Decimal("10.00"), selling_price=Decimal("20.00"))
    db_session.add(prod)
    db_session.flush()
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=30, movement_type=StockMovementType.INITIAL_STOCK
    )
    db_session.commit()

    svc = ReservationService(db_session)
    with pytest.raises(InsufficientStockError):
        svc.create_reservation(StockReservationCreate(product_id=prod.id, warehouse_id=wh.id, quantity=50))

    r1 = svc.create_reservation(StockReservationCreate(product_id=prod.id, warehouse_id=wh.id, quantity=10))
    assert r1.status == "active"
    r1 = svc.release_reservation(r1.id)
    assert r1.status == "released"

    r2 = svc.create_reservation(StockReservationCreate(product_id=prod.id, warehouse_id=wh.id, quantity=10))
    r2.expires_at = datetime.now(UTC) - timedelta(hours=1)
    db_session.commit()
    assert svc.expire_stale_reservations() == 1

    r3 = svc.create_reservation(StockReservationCreate(product_id=prod.id, warehouse_id=wh.id, quantity=5))
    assert svc.fulfill_reservation(r3.id).status == "fulfilled"


def test_backorders_and_bin_allocation(db_session: Session) -> None:
    """Verify backorder FIFO allocation and multi-bin putaway/picking/move."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    cust = Customer(code="CUST-BO", name="Backorder Customer")
    prod = Product(sku="SKU-BO-01", name="Backordered Item", purchase_price=Decimal("15.00"), selling_price=Decimal("30.00"))
    db_session.add_all([cust, prod])
    db_session.flush()

    zone_pick = WarehouseZone(warehouse_id=wh.id, code="Z-PICK", name="Picking", zone_type="picking")
    zone_bulk = WarehouseZone(warehouse_id=wh.id, code="Z-BULK", name="Bulk", zone_type="bulk")
    db_session.add_all([zone_pick, zone_bulk])
    db_session.flush()
    bin1 = WarehouseBin(zone_id=zone_pick.id, code="P-01", capacity_units=50)
    bin2 = WarehouseBin(zone_id=zone_bulk.id, code="B-01", capacity_units=100)
    db_session.add_all([bin1, bin2])
    db_session.commit()

    bo_svc = BackorderService(db_session)
    bo = bo_svc.create_backorder(
        BackorderCreate(product_id=prod.id, warehouse_id=wh.id, customer_id=cust.id, quantity_requested=12)
    )
    assert bo.quantity_remaining == 12

    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=10, movement_type=StockMovementType.PURCHASE_RECEIPT
    )
    alloc = bo_svc.allocate_available_stock(prod.id, wh.id)
    assert alloc["allocated_units"] == 10
    db_session.refresh(bo)
    assert bo.status == "partially_fulfilled"

    bin_svc = BinAllocatorService(db_session)
    bin_svc.putaway(BinPutawayRequest(bin_id=bin1.id, product_id=prod.id, quantity=8))
    bin_svc.putaway(BinPutawayRequest(bin_id=bin2.id, product_id=prod.id, quantity=20))
    with pytest.raises(BusinessRuleError):
        bin_svc.putaway(BinPutawayRequest(bin_id=bin1.id, product_id=prod.id, quantity=100))

    plan = bin_svc.generate_pick_plan(wh.id, prod.id, 12, commit_pick=True)
    assert plan[0]["bin_code"] == "P-01"
    assert sum(p["pick_quantity"] for p in plan) == 12

    moved = bin_svc.move_between_bins(
        BinMoveRequest(source_bin_id=bin2.id, destination_bin_id=bin1.id, product_id=prod.id, quantity=5)
    )
    assert moved["moved_quantity"] == 5
