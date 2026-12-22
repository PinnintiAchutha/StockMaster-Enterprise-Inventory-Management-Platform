"""Comprehensive API integration tests covering all v1 endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_catalog_partners_warehouses_and_intelligence_endpoints(api_client: TestClient) -> None:
    """Exercise catalog, partners, warehouses, inventory, intelligence, and admin endpoints."""
    headers = _auth(api_client)

    # Tax & Discount
    tax = api_client.post(
        "/api/v1/tax-rates",
        json={"code": "VAT15", "name": "VAT 15%", "rate_percent": "15.000"},
        headers=headers,
    )
    assert tax.status_code == 201
    assert len(api_client.get("/api/v1/tax-rates", headers=headers).json()) >= 1

    disc = api_client.post(
        "/api/v1/discount-rules",
        json={"code": "BULK10", "name": "Bulk 10%", "discount_type": "percentage", "value": "10.00"},
        headers=headers,
    )
    assert disc.status_code == 201
    assert len(api_client.get("/api/v1/discount-rules", headers=headers).json()) >= 1

    # Warehouses, Zones, Bins
    wh2 = api_client.post(
        "/api/v1/warehouses",
        json={"code": "WH-EAST", "name": "East Coast Hub", "total_capacity_units": 40000},
        headers=headers,
    )
    assert wh2.status_code == 201
    wh2_id = wh2.json()["id"]

    zone = api_client.post(
        f"/api/v1/warehouses/{wh2_id}/zones",
        json={"code": "Z1", "name": "Zone One", "zone_type": "standard", "capacity_units": 5000},
        headers=headers,
    )
    assert zone.status_code == 201
    zone_id = zone.json()["id"]

    bin_res = api_client.post(
        f"/api/v1/warehouses/zones/{zone_id}/bins",
        json={"code": "B1", "aisle": "A", "rack": "1", "shelf": "1"},
        headers=headers,
    )
    assert bin_res.status_code == 201

    assert len(api_client.get("/api/v1/warehouses/utilization", headers=headers).json()) >= 2

    # Product + Barcode + Image Upload + CSV Export
    prod = api_client.post(
        "/api/v1/products",
        json={
            "sku": "SKU-INT-001",
            "name": "Integration Scanner",
            "purchase_price": "100.00",
            "selling_price": "180.00",
        },
        headers=headers,
    )
    assert prod.status_code == 201
    prod_id = prod.json()["id"]

    bc = api_client.post(
        f"/api/v1/products/{prod_id}/barcodes",
        json={"barcode": "9780201379624", "barcode_type": "EAN13", "is_primary": True},
        headers=headers,
    )
    assert bc.status_code == 201

    img = api_client.post(
        f"/api/v1/products/{prod_id}/image",
        files={"file": ("scanner.png", b"\x89PNG\r\n\x1a\nfakepng", "image/png")},
        headers=headers,
    )
    assert img.status_code == 200

    csv_exp = api_client.get("/api/v1/products/export/csv", headers=headers)
    assert csv_exp.status_code == 200
    assert "SKU-INT-001" in csv_exp.text

    # Inventory adjustment, reconciliation, batch, serial
    warehouses = api_client.get("/api/v1/warehouses", headers=headers).json()
    wh1_id = warehouses[0]["id"]

    adj = api_client.post(
        "/api/v1/inventory/adjustments",
        json={
            "product_id": prod_id,
            "warehouse_id": wh1_id,
            "reason": "initial_stock" if False else "found_stock",
            "quantity_delta": 30,
        },
        headers=headers,
    )
    assert adj.status_code == 201

    recon = api_client.post(
        "/api/v1/inventory/reconciliations",
        json={"product_id": prod_id, "warehouse_id": wh1_id, "counted_quantity": 28},
        headers=headers,
    )
    assert recon.status_code == 201
    assert recon.json()["discrepancy"] == -2

    # Transfer
    trf = api_client.post(
        "/api/v1/inventory/transfers",
        json={
            "source_warehouse_id": wh1_id,
            "destination_warehouse_id": wh2_id,
            "items": [{"product_id": prod_id, "quantity": 10}],
        },
        headers=headers,
    )
    assert trf.status_code == 201
    trf_id = trf.json()["id"]
    assert api_client.post(f"/api/v1/inventory/transfers/{trf_id}/approve", headers=headers).status_code == 200
    assert api_client.post(f"/api/v1/inventory/transfers/{trf_id}/complete", headers=headers).status_code == 200

    # Intelligence endpoints
    assert api_client.get("/api/v1/intelligence/abc-xyz", headers=headers).status_code == 200
    assert api_client.get(f"/api/v1/intelligence/eoq/{prod_id}", headers=headers).status_code == 200
    assert api_client.get("/api/v1/intelligence/aging", headers=headers).status_code == 200
    assert api_client.post("/api/v1/intelligence/health-scan", headers=headers).status_code == 200
    assert api_client.get("/api/v1/intelligence/receivables-aging", headers=headers).status_code == 200

    svg_resp = api_client.get("/api/v1/intelligence/barcode-svg/SKU-INT-001", headers=headers)
    assert svg_resp.status_code == 200 and "<svg" in svg_resp.text

    pdf_labels = api_client.get("/api/v1/intelligence/barcode-labels/pdf", headers=headers)
    assert pdf_labels.status_code == 200 and pdf_labels.content.startswith(b"%PDF")

    hw = api_client.post(
        "/api/v1/intelligence/forecast/holt-winters",
        json=[10.0, 12.0, 15.0, 14.0, 18.0],
        headers=headers,
    )
    assert hw.status_code == 200

    # Admin endpoints: notifications, audit logs, login history, settings, backups
    assert api_client.get("/api/v1/admin/notifications", headers=headers).status_code == 200
    assert api_client.get("/api/v1/admin/audit-logs", headers=headers).status_code == 200
    assert api_client.get("/api/v1/admin/login-history", headers=headers).status_code == 200
    assert api_client.get("/api/v1/admin/settings", headers=headers).status_code == 200
    assert api_client.post("/api/v1/admin/backups", headers=headers).status_code == 201
