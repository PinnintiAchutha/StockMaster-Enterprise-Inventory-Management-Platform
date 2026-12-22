"""Unit and API tests for AdvancedTransferService and ReconciliationEngine."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType, TransferStatus
from stockmaster.models import Product, Warehouse
from stockmaster.schemas.inventory import StockTransferCreate, StockTransferItemCreate
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.reconciliation_engine import ReconciliationEngine
from stockmaster.services.transfer_workflow_service import AdvancedTransferService


def test_in_transit_partial_receipt_and_blind_count(db_session: Session) -> None:
    """Verify in-transit dispatch, partial receipt with damage, and blind count tolerance."""
    wh1 = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    wh2 = Warehouse(code="WH-OPS", name="Ops Warehouse", total_capacity_units=20000)
    prod = Product(
        sku="SKU-OPS-01",
        name="Transfer Ops Item",
        purchase_price=Decimal("20.00"),
        selling_price=Decimal("40.00"),
        min_stock=15,
        reorder_level=20,
    )
    db_session.add_all([wh2, prod])
    db_session.flush()

    inv_svc = InventoryService(db_session)
    inv_svc.apply_stock_change(
        product_id=prod.id, warehouse_id=wh1.id, quantity_delta=100, movement_type=StockMovementType.INITIAL_STOCK
    )
    db_session.commit()

    trf = inv_svc.create_transfer(
        StockTransferCreate(
            source_warehouse_id=wh1.id,
            destination_warehouse_id=wh2.id,
            items=[StockTransferItemCreate(product_id=prod.id, quantity=20)],
        )
    )
    inv_svc.approve_transfer(trf.id)

    adv = AdvancedTransferService(db_session)
    trf = adv.dispatch_in_transit(trf.id)
    assert trf.status == TransferStatus.IN_TRANSIT.value
    assert inv_svc.inv_repo.get_by_product_warehouse(prod.id, wh1.id).quantity_on_hand == 80

    trf = adv.receive_partial_or_damaged(trf.id, product_id=prod.id, received_good_qty=18, damaged_qty=2)
    assert trf.status == TransferStatus.COMPLETED.value
    assert inv_svc.inv_repo.get_by_product_warehouse(prod.id, wh2.id).quantity_on_hand == 18

    rec_eng = ReconciliationEngine(db_session)
    within = rec_eng.evaluate_blind_count(warehouse_id=wh1.id, product_id=prod.id, counted_quantity=79, tolerance_percent=2.0)
    assert within["status"] == "auto_reconciled"

    over = rec_eng.evaluate_blind_count(warehouse_id=wh1.id, product_id=prod.id, counted_quantity=60, tolerance_percent=2.0)
    assert over["status"] == "requires_manager_approval"


def test_warehouse_ops_api(api_client: TestClient) -> None:
    """Verify /warehouse-ops blind count and transfer endpoints."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh1_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-WOPS-1", "name": "Wops Item", "purchase_price": "10.00", "selling_price": "20.00"},
        headers=headers,
    ).json()["id"]
    api_client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": prod_id, "warehouse_id": wh1_id, "reason": "found_stock", "quantity_delta": 50},
        headers=headers,
    )
    res = api_client.post(
        f"/api/v1/warehouse-ops/reconciliations/blind-count?warehouse_id={wh1_id}&product_id={prod_id}&counted_quantity=49&tolerance_percent=5.0",
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["status"] == "auto_reconciled"
