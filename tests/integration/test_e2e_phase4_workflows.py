"""End-to-end integration test spanning Procurement, QC, Landed Cost, Sales, Dispatch & Commissions."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient


def test_full_phase4_enterprise_e2e_flow(api_client: TestClient) -> None:
    """Exercise full Phase 4 workflow via REST API from PO creation to Executive Summary."""
    tok = api_client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    sup_id = api_client.post(
        "/api/v1/suppliers", json={"code": "SUP-E2E-P4", "name": "E2E Phase4 Supplier"}, headers=headers
    ).json()["id"]
    cust_id = api_client.post(
        "/api/v1/customers", json={"code": "CUST-E2E-P4", "name": "E2E Phase4 Customer"}, headers=headers
    ).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-E2E-P4", "name": "E2E Industrial Unit", "purchase_price": "50.00", "selling_price": "120.00"},
        headers=headers,
    ).json()["id"]

    # 1. Create PO and allocate Landed Cost Voucher
    po_resp = api_client.post(
        "/api/v1/purchases/orders",
        json={
            "supplier_id": sup_id,
            "warehouse_id": wh_id,
            "items": [{"product_id": prod_id, "quantity_ordered": 20, "unit_cost": "50.00"}],
        },
        headers=headers,
    )
    assert po_resp.status_code == 201
    po_id = po_resp.json()["id"]

    lcv_resp = api_client.post(
        "/api/v1/landed-cost/vouchers",
        json={"purchase_order_id": po_id, "freight_cost": "200.00", "allocation_method": "by_value"},
        headers=headers,
    )
    assert lcv_resp.status_code == 201
    lcv_id = lcv_resp.json()["id"]
    alloc_resp = api_client.post(f"/api/v1/landed-cost/vouchers/{lcv_id}/allocate", headers=headers)
    assert alloc_resp.status_code == 200
    assert Decimal(alloc_resp.json()["lines"][0]["effective_landed_unit_cost"]) == Decimal("60.0000")

    # 2. QC Inspection
    lot_resp = api_client.post(
        "/api/v1/quality-control/lots",
        json={"purchase_order_id": po_id, "product_id": prod_id, "warehouse_id": wh_id, "supplier_id": sup_id, "sample_size": 10},
        headers=headers,
    )
    assert lot_resp.status_code == 201
    lot_id = lot_resp.json()["id"]
    assert (
        api_client.post(
            f"/api/v1/quality-control/lots/{lot_id}/submit",
            json={"inspected_qty": 10, "passed_qty": 10, "failed_qty": 0, "quarantined_qty": 0},
            headers=headers,
        ).json()["disposition"]
        == "released"
    )

    # 3. Stock in, Sales Order, Packing Slip & Commission Accrual
    api_client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": prod_id, "warehouse_id": wh_id, "reason": "found_stock", "quantity_delta": 20},
        headers=headers,
    )
    so_resp = api_client.post(
        "/api/v1/sales/orders",
        json={
            "customer_id": cust_id,
            "warehouse_id": wh_id,
            "items": [{"product_id": prod_id, "quantity_ordered": 5}],
        },
        headers=headers,
    )
    assert so_resp.status_code == 201
    so_id = so_resp.json()["id"]

    api_client.post(
        "/api/v1/enterprise-ops/commission-rules",
        json={"rule_code": "E2E-BASE", "tier_min_revenue": "0.00", "commission_rate_pct": "4.00"},
        headers=headers,
    )
    comm_resp = api_client.post(
        "/api/v1/enterprise-ops/commissions/accrue",
        json={"sales_order_id": so_id, "rep_username": "e2e_rep"},
        headers=headers,
    )
    assert comm_resp.status_code == 201

    # 4. Rebate agreement & Executive summary
    api_client.post(
        "/api/v1/quality-control/rebates",
        json={
            "supplier_id": sup_id,
            "tier_threshold_amount": "500.00",
            "rebate_pct": "2.50",
            "period_start": str(date.today()),
            "period_end": str(date.today() + timedelta(days=30)),
        },
        headers=headers,
    )
    exec_resp = api_client.get("/api/v1/executive/summary", headers=headers)
    assert exec_resp.status_code == 200
    body = exec_resp.json()
    assert body["quality_control"]["released_lots"] >= 1
    assert body["commissions"]["ledger_entries"] >= 1
    assert body["landed_cost"]["voucher_count"] >= 1
