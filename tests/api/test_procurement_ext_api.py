"""API tests for Procurement Approval Workflows, Lead-Time, and Purchase Planning."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_procurement_ext_api(api_client: TestClient) -> None:
    """Verify approval policies, PO review, lead-time logs, and MRP purchase planning API."""
    headers = _auth(api_client)
    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    sup_id = api_client.post("/api/v1/suppliers", json={"code": "S-MRP", "name": "MRP Sup"}, headers=headers).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-MRP-1", "name": "MRP Item", "purchase_price": "40.00", "selling_price": "80.00"},
        headers=headers,
    ).json()["id"]

    pol = api_client.post(
        "/api/v1/procurement/policies",
        json={"name": "Standard Tier", "required_role": "purchase_manager", "min_amount": "100.00"},
        headers=headers,
    )
    assert pol.status_code == 201
    assert len(api_client.get("/api/v1/procurement/policies", headers=headers).json()) == 1

    po_id = api_client.post(
        "/api/v1/purchases/orders",
        json={
            "supplier_id": sup_id,
            "warehouse_id": wh_id,
            "items": [{"product_id": prod_id, "quantity_ordered": 5, "unit_cost": "40.00"}],
        },
        headers=headers,
    ).json()["id"]

    req = api_client.post(f"/api/v1/procurement/orders/{po_id}/submit-approval", headers=headers)
    assert req.status_code == 201
    req_id = req.json()["id"]
    assert api_client.post(f"/api/v1/procurement/approvals/{req_id}/review?approve=true", headers=headers).status_code == 200
    assert len(api_client.get("/api/v1/procurement/approvals", headers=headers).json()) == 1

    assert api_client.post(
        "/api/v1/procurement/lead-times",
        json={"supplier_id": sup_id, "expected_days": 7, "actual_days": 6},
        headers=headers,
    ).status_code == 201
    assert api_client.get(f"/api/v1/procurement/suppliers/{sup_id}/lead-time-stats", headers=headers).json()["observations"] == 1

    plan = api_client.post(
        "/api/v1/procurement/plan",
        json={"warehouse_id": wh_id, "max_budget": "5000.00", "auto_draft_pos": False},
        headers=headers,
    )
    assert plan.status_code == 200
