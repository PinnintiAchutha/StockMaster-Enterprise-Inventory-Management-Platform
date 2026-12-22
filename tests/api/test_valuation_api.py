"""API integration tests for Advanced Valuation, Shelf-Life, and Serial Lifecycle."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_valuation_shelf_life_and_serial_api(api_client: TestClient) -> None:
    """Verify cost layers, snapshots, shelf-life report, quarantine, and serial events API."""
    headers = _auth(api_client)
    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-VAPI-1", "name": "Valuation API Item", "purchase_price": "30.00", "selling_price": "60.00"},
        headers=headers,
    ).json()["id"]

    layer = api_client.post(
        "/api/v1/valuation/cost-layers",
        json={
            "product_id": prod_id,
            "warehouse_id": wh_id,
            "quantity": 10,
            "base_unit_cost": "30.00",
            "total_landed_charges": "50.00",
        },
        headers=headers,
    )
    assert layer.status_code == 201
    assert float(layer.json()["effective_unit_cost"]) == 35.0

    val = api_client.get(f"/api/v1/valuation/products/{prod_id}", headers=headers)
    assert val.status_code == 200 and float(val.json()["fifo_value"]) == 350.0
    assert api_client.post(f"/api/v1/valuation/products/{prod_id}/snapshot", headers=headers).status_code == 201

    batch = api_client.post(
        "/api/v1/inventory/batches",
        json={
            "product_id": prod_id,
            "warehouse_id": wh_id,
            "batch_number": "LOT-VAPI-1",
            "expiry_date": (date.today() + timedelta(days=12)).isoformat(),
            "initial_quantity": 10,
            "unit_cost": "30.00",
        },
        headers=headers,
    ).json()
    assert len(api_client.get("/api/v1/valuation/shelf-life", headers=headers).json()) >= 1

    qrn = api_client.post(
        "/api/v1/valuation/quarantine",
        json={"batch_id": batch["id"], "quantity": 3, "reason": "Temp excursion"},
        headers=headers,
    ).json()
    assert api_client.post(
        f"/api/v1/valuation/quarantine/{qrn['id']}/resolve?action=release",
        headers=headers,
    ).status_code == 200

    serial = api_client.post(
        "/api/v1/inventory/serials",
        json={"product_id": prod_id, "warehouse_id": wh_id, "serial_number": "SN-VAPI-1"},
        headers=headers,
    ).json()
    assert api_client.post(
        f"/api/v1/valuation/serials/{serial['id']}/events",
        json={"event_type": "sold", "reference_number": "SO-VAPI-1"},
        headers=headers,
    ).status_code == 201
    assert api_client.get(f"/api/v1/valuation/serials/{serial['id']}/history", headers=headers).json()["status"] == "sold"
