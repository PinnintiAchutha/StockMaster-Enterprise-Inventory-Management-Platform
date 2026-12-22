"""Unit and API tests for SeasonalAnalyticsService, KittingService, and DockCapacityService."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import ConflictError
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Product, Warehouse
from stockmaster.services.intelligence.seasonal_analytics import SeasonalAnalyticsService
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.kitting_service import (
    DockAppointmentCreate,
    DockCapacityService,
    KitComponentInput,
    KitCreate,
    KittingService,
)


def test_seasonal_kitting_and_dock_scheduling(db_session: Session) -> None:
    """Verify seasonality indices, purchase spend forecast, BOM kitting, and dock conflict checks."""
    seed_sample_data(db_session)
    seas = SeasonalAnalyticsService(db_session)
    s_idx = seas.get_sales_seasonality()
    assert s_idx["total_orders_analyzed"] >= 1
    p_fc = seas.forecast_purchase_spend(months_ahead=3)
    assert len(p_fc["forecast"]) == 3

    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prods = db_session.query(Product).limit(3).all()
    inv_svc = InventoryService(db_session)
    inv_svc.apply_stock_change(
        product_id=prods[1].id, warehouse_id=wh.id, quantity_delta=50, movement_type=StockMovementType.INITIAL_STOCK, unit_cost=Decimal("10.00")
    )
    inv_svc.apply_stock_change(
        product_id=prods[2].id, warehouse_id=wh.id, quantity_delta=50, movement_type=StockMovementType.INITIAL_STOCK, unit_cost=Decimal("5.00")
    )
    db_session.commit()

    kit_svc = KittingService(db_session)
    kit = kit_svc.create_kit(
        KitCreate(
            kit_code="KIT-BUNDLE-1",
            finished_product_id=prods[0].id,
            name="Starter Bundle",
            components=[
                KitComponentInput(component_product_id=prods[1].id, quantity_required=2),
                KitComponentInput(component_product_id=prods[2].id, quantity_required=1),
            ],
        )
    )
    res = kit_svc.assemble_kit(kit.id, wh.id, 5)
    assert res["assembled_quantity"] == 5

    dock_svc = DockCapacityService(db_session)
    t0 = datetime.now(UTC) + timedelta(hours=2)
    dock_svc.schedule_appointment(
        DockAppointmentCreate(
            warehouse_id=wh.id,
            dock_door="DOOR-1",
            appointment_type="inbound",
            scheduled_start=t0,
            scheduled_end=t0 + timedelta(hours=2),
        )
    )
    with pytest.raises(ConflictError):
        dock_svc.schedule_appointment(
            DockAppointmentCreate(
                warehouse_id=wh.id,
                dock_door="DOOR-1",
                appointment_type="outbound",
                scheduled_start=t0 + timedelta(minutes=30),
                scheduled_end=t0 + timedelta(hours=3),
            )
        )


def test_operations_kitting_seasonal_api(api_client: TestClient) -> None:
    """Verify /operations seasonality, purchase-forecast, kits, and docks API."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    p1 = api_client.post("/api/v1/products", json={"sku": "SKU-KIT-F", "name": "Kit Finished", "purchase_price": "20.00", "selling_price": "50.00"}, headers=headers).json()["id"]
    p2 = api_client.post("/api/v1/products", json={"sku": "SKU-KIT-C", "name": "Kit Comp", "purchase_price": "5.00", "selling_price": "10.00"}, headers=headers).json()["id"]

    api_client.post("/api/v1/inventory/adjustments", json={"product_id": p2, "warehouse_id": wh_id, "reason": "found_stock", "quantity_delta": 20}, headers=headers)

    kit = api_client.post(
        "/api/v1/operations/kits",
        json={"kit_code": "KIT-API-1", "finished_product_id": p1, "name": "API Kit", "components": [{"component_product_id": p2, "quantity_required": 2}]},
        headers=headers,
    )
    assert kit.status_code == 201
    assert api_client.post(f"/api/v1/operations/kits/{kit.json()['id']}/assemble?warehouse_id={wh_id}&quantity=3", headers=headers).status_code == 200

    t0 = (datetime.now(UTC) + timedelta(hours=4)).isoformat()
    t1 = (datetime.now(UTC) + timedelta(hours=5)).isoformat()
    assert api_client.post(
        "/api/v1/operations/docks",
        json={"warehouse_id": wh_id, "dock_door": "D-A", "appointment_type": "inbound", "scheduled_start": t0, "scheduled_end": t1},
        headers=headers,
    ).status_code == 201
    assert len(api_client.get("/api/v1/operations/docks", headers=headers).json()) == 1
    assert api_client.get("/api/v1/operations/analytics/seasonality", headers=headers).status_code == 200
    assert api_client.get("/api/v1/operations/analytics/purchase-forecast", headers=headers).status_code == 200
