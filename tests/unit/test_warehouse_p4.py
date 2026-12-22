"""Unit and API tests for Warehouse Hierarchy, Packing Slips, and Warehouse Audit Sessions."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import Customer, Product, Warehouse, WarehouseBin, WarehouseZone
from stockmaster.schemas.sales import SalesItemCreate, SalesOrderCreate
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.sales_service import SalesService
from stockmaster.services.warehouse_p4_service import (
    AuditCountInput,
    AuditSessionCreate,
    PackingDispatchService,
    PackingSlipCreate,
    WarehouseAuditService,
    WarehouseHierarchyService,
)


def test_hierarchy_packing_and_warehouse_audit(db_session: Session) -> None:
    """Verify location tree, packing slip dispatch, and audit session reconciliation."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    z = WarehouseZone(warehouse_id=wh.id, code="Z-H1", name="High Bay", zone_type="standard")
    db_session.add(z)
    db_session.flush()
    db_session.add(WarehouseBin(zone_id=z.id, code="H1-01", aisle="H", rack="1", shelf="1"))

    cust = Customer(code="CUST-P4W", name="P4W Customer")
    prod = Product(sku="SKU-P4W-1", name="P4W Item", purchase_price=Decimal("10.00"), selling_price=Decimal("25.00"))
    db_session.add_all([cust, prod])
    db_session.flush()
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=40, movement_type=StockMovementType.INITIAL_STOCK
    )
    db_session.commit()

    tree = WarehouseHierarchyService(db_session).get_location_tree(wh.id)
    assert len(tree["zones"]) == 1 and len(tree["zones"][0]["bins"]) == 1

    so = SalesService(db_session).create_sales_order(
        SalesOrderCreate(customer_id=cust.id, warehouse_id=wh.id, items=[SalesItemCreate(product_id=prod.id, quantity_ordered=5)])
    )
    pck = PackingDispatchService(db_session)
    slip = pck.create_packing_slip(PackingSlipCreate(sales_order_id=so.id, carton_count=2, total_weight_kg=Decimal("4.50"), carrier="UPS"))
    slip = pck.mark_dispatched(slip.id, "1Z-P4W-99")
    assert slip.status == "dispatched"

    aud = WarehouseAuditService(db_session)
    sess = aud.start_audit(AuditSessionCreate(warehouse_id=wh.id, audit_type="spot_check"))
    res = aud.record_counts_and_complete(sess.id, [AuditCountInput(product_id=prod.id, counted_quantity=38)])
    assert res["total_abs_variance"] == 2
    assert InventoryService(db_session).inv_repo.get_total_on_hand(prod.id) == 38


def test_warehouse_p4_api(api_client: TestClient) -> None:
    """Verify /warehouse-p4 location-tree, packing-slips, and audits endpoints."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    cust_id = api_client.post("/api/v1/customers", json={"code": "C-P4W", "name": "P4W Cust"}, headers=headers).json()["id"]
    prod_id = api_client.post("/api/v1/products", json={"sku": "SKU-P4WA", "name": "P4WA Item", "purchase_price": "10.00", "selling_price": "20.00"}, headers=headers).json()["id"]
    api_client.post("/api/v1/inventory/adjustments", json={"product_id": prod_id, "warehouse_id": wh_id, "reason": "found_stock", "quantity_delta": 20}, headers=headers)
    so_id = api_client.post("/api/v1/sales/orders", json={"customer_id": cust_id, "warehouse_id": wh_id, "items": [{"product_id": prod_id, "quantity_ordered": 3}]}, headers=headers).json()["id"]

    assert api_client.get(f"/api/v1/warehouse-p4/{wh_id}/location-tree", headers=headers).status_code == 200
    slip = api_client.post("/api/v1/warehouse-p4/packing-slips", json={"sales_order_id": so_id, "carton_count": 1}, headers=headers).json()
    assert api_client.post(f"/api/v1/warehouse-p4/packing-slips/{slip['id']}/dispatch?tracking_number=TRK1", headers=headers).json()["status"] == "dispatched"
    assert len(api_client.get("/api/v1/warehouse-p4/packing-slips", headers=headers).json()) == 1

    aud = api_client.post("/api/v1/warehouse-p4/audits", json={"warehouse_id": wh_id}, headers=headers).json()
    comp = api_client.post(f"/api/v1/warehouse-p4/audits/{aud['id']}/complete", json=[{"product_id": prod_id, "counted_quantity": 19}], headers=headers)
    assert comp.status_code == 200 and comp.json()["total_abs_variance"] == 1
