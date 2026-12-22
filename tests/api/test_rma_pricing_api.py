"""API tests for Pick-Pack-Ship, RMA, and Pricing/Tax Engine endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_commerce_waves_rma_and_pricing_api(api_client: TestClient) -> None:
    """Verify fulfillment waves, RMA inspection/refund, and tiered pricing quote API."""
    headers = _auth(api_client)
    wh_id = api_client.get("/api/v1/warehouses", headers=headers).json()[0]["id"]
    cust_id = api_client.post("/api/v1/customers", json={"code": "C-COM", "name": "Commerce Cust"}, headers=headers).json()["id"]
    prod_id = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-COM-1", "name": "Commerce Item", "purchase_price": "20.00", "selling_price": "50.00", "tax_percent": "10.000"},
        headers=headers,
    ).json()["id"]

    api_client.post(
        "/api/v1/inventory/adjustments",
        json={"product_id": prod_id, "warehouse_id": wh_id, "reason": "found_stock", "quantity_delta": 30},
        headers=headers,
    )
    so_id = api_client.post(
        "/api/v1/sales/orders",
        json={"customer_id": cust_id, "warehouse_id": wh_id, "items": [{"product_id": prod_id, "quantity_ordered": 5}]},
        headers=headers,
    ).json()["id"]

    wave = api_client.post("/api/v1/commerce/waves", json={"sales_order_id": so_id}, headers=headers).json()
    assert api_client.post(f"/api/v1/commerce/waves/{wave['id']}/pick", headers=headers).json()["status"] == "packing"
    assert api_client.post(f"/api/v1/commerce/waves/{wave['id']}/pack", headers=headers).json()["status"] == "packed"
    assert api_client.post(
        f"/api/v1/commerce/waves/{wave['id']}/ship?carrier=UPS&tracking_number=1Z999", headers=headers
    ).json()["status"] == "shipped"
    assert len(api_client.get("/api/v1/commerce/waves", headers=headers).json()) == 1

    rma = api_client.post(
        "/api/v1/commerce/rma",
        json={"sales_order_id": so_id, "product_id": prod_id, "quantity": 1, "reason": "Damaged box"},
        headers=headers,
    ).json()
    assert api_client.post(f"/api/v1/commerce/rma/{rma['id']}/approve", headers=headers).status_code == 200
    assert api_client.post(
        f"/api/v1/commerce/rma/{rma['id']}/inspect-refund",
        json={"inspection_grade": "B_open_box", "refund_amount": "50.00"},
        headers=headers,
    ).json()["status"] == "refunded"
    assert len(api_client.get("/api/v1/commerce/rma", headers=headers).json()) == 1

    assert api_client.post(
        "/api/v1/commerce/tiered-discounts",
        json={"name": "5+ 10% Off", "product_id": prod_id, "min_quantity": 5, "discount_percent": "10.00"},
        headers=headers,
    ).status_code == 201
    quote = api_client.post(
        "/api/v1/commerce/quote",
        json={"product_id": prod_id, "quantity": 5},
        headers=headers,
    ).json()
    assert quote["tiered_discount_percent"] == 10.0
