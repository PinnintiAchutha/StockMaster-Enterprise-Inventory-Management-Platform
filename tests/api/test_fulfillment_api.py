"""API integration tests for Reservations, Backorders, and Bin Allocation."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_fulfillment_api_endpoints(api_client: TestClient) -> None:
    """Verify reservation, backorder, and bin endpoints end-to-end."""
    headers = _auth(api_client)
    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-FUL-1", "name": "Fulfillment Item", "purchase_price": "10.00", "selling_price": "20.00"},
        headers=headers,
    ).json()["id"]
    cust_id = api_client.post(
        "/api/v1/customers",
        json={"code": "C-FUL", "name": "Fulfillment Cust"},
        headers=headers,
    ).json()["id"]

    api_client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": prod_id, "warehouse_id": wh_id, "reason": "found_stock", "quantity_delta": 20},
        headers=headers,
    )

    res = api_client.post(
        "/api/v1/fulfillment/reservations",
        json={"product_id": prod_id, "warehouse_id": wh_id, "quantity": 5, "priority": "high"},
        headers=headers,
    )
    assert res.status_code == 201
    res_id = res.json()["id"]
    assert len(api_client.get("/api/v1/fulfillment/reservations", headers=headers).json()) == 1
    assert api_client.post(f"/api/v1/fulfillment/reservations/{res_id}/release", headers=headers).status_code == 200
    assert api_client.post("/api/v1/fulfillment/reservations/expire-stale", headers=headers).status_code == 200

    bo = api_client.post(
        "/api/v1/fulfillment/backorders",
        json={"product_id": prod_id, "warehouse_id": wh_id, "customer_id": cust_id, "quantity_requested": 4},
        headers=headers,
    )
    assert bo.status_code == 201
    assert api_client.post(
        f"/api/v1/fulfillment/backorders/allocate?product_id={prod_id}&warehouse_id={wh_id}",
        headers=headers,
    ).json()["allocated_units"] == 4

    z_id = api_client.post(
        f"/api/v1/warehouses/{wh_id}/zones",
        json={"code": "ZP", "name": "Pick", "zone_type": "picking"},
        headers=headers,
    ).json()["id"]
    b_id = api_client.post(
        f"/api/v1/warehouses/zones/{z_id}/bins",
        json={"code": "BIN-1", "capacity_units": 100},
        headers=headers,
    ).json()["id"]
    assert api_client.post(
        "/api/v1/fulfillment/bins/putaway",
        json={"bin_id": b_id, "product_id": prod_id, "quantity": 10},
        headers=headers,
    ).status_code == 201
    assert len(api_client.get(
        f"/api/v1/fulfillment/bins/pick-plan?warehouse_id={wh_id}&product_id={prod_id}&quantity=5",
        headers=headers,
    ).json()) == 1
    assert len(api_client.get("/api/v1/fulfillment/bins/balances", headers=headers).json()) == 1
