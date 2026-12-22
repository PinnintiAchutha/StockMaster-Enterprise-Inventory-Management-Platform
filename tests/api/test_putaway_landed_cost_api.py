"""API tests for Putaway Rule Engine and PO Landed Cost Allocation endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_putaway_recommend_and_landed_cost_api(api_client: TestClient) -> None:
    """Verify /warehouse-ops/putaway/recommend and /purchases/{id}/landed-cost endpoints."""
    headers = _auth(api_client)
    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    z_id = api_client.post(
        f"/api/v1/warehouses/{wh_id}/zones",
        json={"code": "Z-PUT", "name": "Putaway Pick", "zone_type": "picking"},
        headers=headers,
    ).json()["id"]
    api_client.post(
        f"/api/v1/warehouses/zones/{z_id}/bins",
        json={"code": "PUT-01", "capacity_units": 200},
        headers=headers,
    )

    sup_id = api_client.post("/api/v1/suppliers", json={"code": "S-PUT", "name": "Putaway Sup"}, headers=headers).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-PUT-1", "name": "Putaway Item", "purchase_price": "25.00", "selling_price": "50.00"},
        headers=headers,
    ).json()["id"]

    rec = api_client.get(
        f"/api/v1/warehouse-ops/putaway/recommend?warehouse_id={wh_id}&product_id={prod_id}&quantity=15",
        headers=headers,
    )
    assert rec.status_code == 200
    assert rec.json()["matched"] is True

    po_id = api_client.post(
        "/api/v1/purchases/orders",
        json={
            "supplier_id": sup_id,
            "warehouse_id": wh_id,
            "items": [{"product_id": prod_id, "quantity_ordered": 10, "unit_cost": "25.00"}],
        },
        headers=headers,
    ).json()["id"]

    lc = api_client.post(
        f"/api/v1/warehouse-ops/purchases/{po_id}/landed-cost?freight_cost=50.00&customs_duty=25.00&method=by_quantity",
        headers=headers,
    )
    assert lc.status_code == 200
    assert lc.json()["total_landed_charges"] == 75.0
