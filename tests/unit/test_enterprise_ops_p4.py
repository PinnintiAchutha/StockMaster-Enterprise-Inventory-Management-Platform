"""Unit and API tests for Sales Territories, Commissions, Alert Rules, and Warehouse Slotting."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import (
    Customer,
    Notification,
    Product,
    Warehouse,
    WarehouseBin,
    WarehouseZone,
)
from stockmaster.schemas.enterprise_ops_p4 import (
    AlertRuleCreate,
    CommissionCalculateInput,
    CommissionRuleCreate,
    TerritoryCreate,
)
from stockmaster.schemas.sales import SalesItemCreate, SalesOrderCreate
from stockmaster.services.alert_slotting_service import (
    LocalAlertRuleEngine,
    WarehouseSlottingOptimizer,
)
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.sales_commission_service import SalesTerritoryCommissionService
from stockmaster.services.sales_service import SalesService


def test_territory_and_tiered_commission_workflow(db_session: Session) -> None:
    """Verify territory creation, tiered rule selection, commission accrual, and approval."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    cust = Customer(code="CUST-COMM-1", name="Commission Enterprise")
    prod = Product(sku="SKU-COMM-1", name="Enterprise Server", purchase_price=Decimal("400.00"), selling_price=Decimal("1000.00"))
    db_session.add_all([cust, prod])
    db_session.flush()
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=20, movement_type=StockMovementType.INITIAL_STOCK
    )
    so = SalesService(db_session).create_sales_order(
        SalesOrderCreate(customer_id=cust.id, warehouse_id=wh.id, items=[SalesItemCreate(product_id=prod.id, quantity_ordered=2)])
    )

    svc = SalesTerritoryCommissionService(db_session)
    terr = svc.create_territory(
        TerritoryCreate(code="NA-EAST", name="North America East", region="East", target_revenue=Decimal("100000.00"))
    )
    svc.create_commission_rule(
        CommissionRuleCreate(
            rule_code="TIER-STD",
            territory_id=terr.id,
            tier_min_revenue=Decimal("0.00"),
            commission_rate_pct=Decimal("3.00"),
        )
    )
    svc.create_commission_rule(
        CommissionRuleCreate(
            rule_code="TIER-HIGH",
            territory_id=terr.id,
            tier_min_revenue=Decimal("1500.00"),
            commission_rate_pct=Decimal("5.00"),
            bonus_flat_amount=Decimal("50.00"),
        )
    )

    entry = svc.accrue_commission(
        CommissionCalculateInput(sales_order_id=so.id, rep_username="alice_rep", territory_id=terr.id)
    )
    assert entry.commission_rate_pct == Decimal("5.00")
    assert entry.commission_amount == Decimal("150.00")

    approved = svc.approve_commission(entry.id)
    assert approved.status == "approved"
    summary = svc.rep_summary("alice_rep")
    assert summary["order_count"] == 1
    assert summary["approved_commission_amount"] == "150.00"


def test_local_alert_rules_and_warehouse_slotting(db_session: Session) -> None:
    """Verify local alert rule evaluation, notification emission, slotting, and pick-path optimization."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    z_pick = WarehouseZone(warehouse_id=wh.id, code="Z-PICK", name="Golden Picking", zone_type="picking")
    z_bulk = WarehouseZone(warehouse_id=wh.id, code="Z-BULK", name="Reserve Bulk", zone_type="bulk")
    db_session.add_all([z_pick, z_bulk])
    db_session.flush()
    db_session.add_all(
        [
            WarehouseBin(zone_id=z_pick.id, code="P-A1", aisle="A", rack="1", shelf="1"),
            WarehouseBin(zone_id=z_pick.id, code="P-B4", aisle="B", rack="4", shelf="2"),
            WarehouseBin(zone_id=z_bulk.id, code="B-Z9", aisle="Z", rack="9", shelf="4"),
        ]
    )
    prod = Product(sku="SKU-SLOT-1", name="Fast Mover", purchase_price=Decimal("5.00"), selling_price=Decimal("12.00"))
    db_session.add(prod)
    db_session.flush()
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=200, movement_type=StockMovementType.INITIAL_STOCK
    )
    InventoryService(db_session).apply_stock_change(
        product_id=prod.id, warehouse_id=wh.id, quantity_delta=-60, movement_type=StockMovementType.SALES_DISPATCH
    )

    alert_eng = LocalAlertRuleEngine(db_session)
    alert_eng.create_rule(
        AlertRuleCreate(
            rule_code="LOW-SOH",
            name="Critical Low Stock",
            metric_key="stock_on_hand",
            operator="lt",
            threshold_value=Decimal("25"),
            severity="critical",
        )
    )
    evals = alert_eng.evaluate_metrics({"stock_on_hand": 10})
    assert len(evals) == 1 and evals[0].triggered is True
    assert db_session.query(Notification).filter_by(notification_type="alert_rule").count() >= 1

    opt = WarehouseSlottingOptimizer(db_session)
    recs = opt.recommend_slotting(wh.id)
    fast_rec = next(r for r in recs if r.sku == "SKU-SLOT-1")
    assert fast_rec.velocity_class == "fast"
    assert fast_rec.recommended_bin_code == "P-A1"

    path = opt.optimize_pick_path(wh.id, ["B-Z9", "P-A1", "P-B4"])
    assert path.total_stops == 3
    assert path.stops[0].bin_code == "P-A1"


def test_enterprise_ops_api(api_client: TestClient) -> None:
    """Verify /api/v1/enterprise-ops endpoints end-to-end."""
    tok = api_client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    terr_resp = api_client.post(
        "/api/v1/enterprise-ops/territories",
        json={"code": "EMEA-1", "name": "EMEA North", "region": "EMEA", "country": "DE"},
        headers=headers,
    )
    assert terr_resp.status_code == 201

    rule_resp = api_client.post(
        "/api/v1/enterprise-ops/alert-rules",
        json={
            "rule_code": "HIGH-DEFECT",
            "name": "High Defect Rate",
            "metric_key": "defect_rate_pct",
            "operator": "gt",
            "threshold_value": "5.0",
            "severity": "warning",
        },
        headers=headers,
    )
    assert rule_resp.status_code == 201

    eval_resp = api_client.post(
        "/api/v1/enterprise-ops/alert-rules/evaluate",
        json={"defect_rate_pct": "7.5"},
        headers=headers,
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()[0]["triggered"] is True
    assert api_client.get(f"/api/v1/enterprise-ops/warehouses/{wh_id}/slotting", headers=headers).status_code == 200
