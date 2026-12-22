"""Unit and API tests for Dashboard Customization, Consignment, Drop-Shipping, and DB Diagnostics."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Customer, Product, Supplier, User, Warehouse
from stockmaster.schemas.sales import SalesItemCreate, SalesOrderCreate
from stockmaster.services.enterprise_ext_service import (
    ConsignmentCreate,
    ConsignmentDropShipService,
    DashboardCustomizationService,
    DatabaseDiagnosticsService,
    DropShipCreate,
    SavedFilterCreate,
    WidgetConfigCreate,
)
from stockmaster.services.sales_service import SalesService


def test_dashboard_custom_consignment_dropship_and_db_ops(db_session: Session) -> None:
    """Verify widget configs, saved filters, consignment consumption, drop-ship, and DB stats."""
    seed_sample_data(db_session)
    admin = db_session.query(User).filter_by(username="admin").one()
    sup = db_session.query(Supplier).first()
    cust = db_session.query(Customer).first()
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = db_session.query(Product).first()
    assert sup is not None and cust is not None and prod is not None

    dash = DashboardCustomizationService(db_session)
    w = dash.upsert_widget(
        admin.id,
        WidgetConfigCreate(widget_key="kpi_value", title="Total Value", position_order=1, config={"color": "blue"}),
    )
    assert w.widget_key == "kpi_value"
    assert len(dash.list_widgets(admin.id)) == 1
    dash.save_filter(admin.id, SavedFilterCreate(module="products", name="Low Stock", filters={"min_stock": 10}))
    assert len(dash.list_filters(admin.id, module="products")) == 1

    cd_svc = ConsignmentDropShipService(db_session)
    csg = cd_svc.receive_consignment(
        ConsignmentCreate(
            supplier_id=sup.id,
            product_id=prod.id,
            warehouse_id=wh.id,
            quantity_received=20,
            agreed_unit_cost=Decimal("25.00"),
        ),
        actor=admin,
    )
    consumed = cd_svc.consume_consignment(csg.id, 8)
    assert consumed["payable_to_supplier"] == 200.0
    assert consumed["remaining_quantity"] == 12

    so = SalesService(db_session).create_sales_order(
        SalesOrderCreate(
            customer_id=cust.id,
            warehouse_id=wh.id,
            items=[SalesItemCreate(product_id=prod.id, quantity_ordered=2)],
        )
    )
    ds = cd_svc.create_dropship(
        DropShipCreate(
            sales_order_id=so.id,
            supplier_id=sup.id,
            product_id=prod.id,
            quantity=2,
            supplier_unit_cost=Decimal("30.00"),
            expected_ship_date=date.today() + timedelta(days=2),
        ),
        actor=admin,
    )
    ds = cd_svc.mark_dropship_shipped(ds.id, "TRK-DS-999")
    assert ds.status == "shipped"

    db_diag = DatabaseDiagnosticsService(db_session)
    stats = db_diag.get_table_stats()
    assert len(stats) >= 40
    assert db_diag.run_analyze()["status"] == "analyzed"


def test_enterprise_ext_api_endpoints(api_client: TestClient) -> None:
    """Verify /enterprise dashboard, consignment, dropship, and db diagnostics endpoints."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    sup_id = api_client.post("/api/v1/suppliers", json={"code": "S-ENT", "name": "Ent Sup"}, headers=headers).json()["id"]
    cust_id = api_client.post("/api/v1/customers", json={"code": "C-ENT", "name": "Ent Cust"}, headers=headers).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-ENT-1", "name": "Ent Item", "purchase_price": "15.00", "selling_price": "30.00"},
        headers=headers,
    ).json()["id"]

    api_client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": prod_id, "warehouse_id": wh_id, "reason": "found_stock", "quantity_delta": 10},
        headers=headers,
    )
    so_id = api_client.post(
        "/api/v1/sales/orders",
        json={"customer_id": cust_id, "warehouse_id": wh_id, "items": [{"product_id": prod_id, "quantity_ordered": 2}]},
        headers=headers,
    ).json()["id"]

    assert api_client.post(
        "/api/v1/enterprise/dashboard/widgets",
        json={"widget_key": "sales_chart", "title": "Monthly Sales", "position_order": 1},
        headers=headers,
    ).status_code == 201
    assert len(api_client.get("/api/v1/enterprise/dashboard/widgets", headers=headers).json()) == 1

    assert api_client.post(
        "/api/v1/enterprise/filters",
        json={"module": "inventory", "name": "Critical", "filters": {"qty": 0}},
        headers=headers,
    ).status_code == 201
    assert len(api_client.get("/api/v1/enterprise/filters?module=inventory", headers=headers).json()) == 1

    csg = api_client.post(
        "/api/v1/enterprise/consignment",
        json={"supplier_id": sup_id, "product_id": prod_id, "warehouse_id": wh_id, "quantity_received": 10, "agreed_unit_cost": "15.00"},
        headers=headers,
    ).json()
    assert api_client.post(f"/api/v1/enterprise/consignment/{csg['id']}/consume?quantity=4", headers=headers).json()["remaining_quantity"] == 6
    assert len(api_client.get("/api/v1/enterprise/consignment", headers=headers).json()) == 1

    ds = api_client.post(
        "/api/v1/enterprise/dropship",
        json={"sales_order_id": so_id, "supplier_id": sup_id, "product_id": prod_id, "quantity": 2, "supplier_unit_cost": "14.00"},
        headers=headers,
    ).json()
    assert api_client.post(f"/api/v1/enterprise/dropship/{ds['id']}/ship?tracking_number=DS-111", headers=headers).json()["status"] == "shipped"
    assert len(api_client.get("/api/v1/enterprise/dropship", headers=headers).json()) == 1

    assert len(api_client.get("/api/v1/enterprise/db/table-stats", headers=headers).json()) >= 40
    assert api_client.post("/api/v1/enterprise/db/analyze", headers=headers).json()["status"] == "analyzed"
