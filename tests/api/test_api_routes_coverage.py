"""Comprehensive API route tests covering CRUD, edge cases, and analytics/reporting routes."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_full_api_crud_and_workflow_coverage(api_client: TestClient) -> None:
    """Exercise all v1 CRUD, workflow, analytics, and reporting endpoints."""
    headers = _auth(api_client)

    # Change password & login back
    cp = api_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "Admin@12345", "new_password": "Admin@123456"},
        headers=headers,
    )
    assert cp.status_code == 200
    headers = {
        "Authorization": f"Bearer {api_client.post('/api/v1/auth/login', json={'username': 'admin', 'password': 'Admin@123456'}).json()['access_token']}"
    }

    # Branches, Roles, Permissions, Users
    br = api_client.post("/api/v1/branches", json={"code": "BR-API", "name": "API Branch"}, headers=headers)
    assert br.status_code == 201
    br_id = br.json()["id"]
    assert api_client.patch(f"/api/v1/branches/{br_id}", json={"city": "Denver"}, headers=headers).status_code == 200
    assert len(api_client.get("/api/v1/branches", headers=headers).json()) >= 2

    role = api_client.post(
        "/api/v1/roles",
        json={"name": "ops_lead", "display_name": "Ops Lead", "permission_codes": ["dashboard:read"]},
        headers=headers,
    )
    assert role.status_code == 201
    r_id = role.json()["id"]
    assert api_client.patch(
        f"/api/v1/roles/{r_id}",
        json={"display_name": "Operations Lead", "permission_codes": ["dashboard:read", "products:read"]},
        headers=headers,
    ).status_code == 200
    assert len(api_client.get("/api/v1/permissions", headers=headers).json()) >= 30

    usr = api_client.post(
        "/api/v1/users",
        json={
            "username": "ops1",
            "email": "ops1@stockmaster.com",
            "full_name": "Ops User",
            "password": "OpsUser#2026",
            "role_id": r_id,
            "branch_id": br_id,
        },
        headers=headers,
    )
    assert usr.status_code == 201
    u_id = usr.json()["id"]
    assert api_client.patch(f"/api/v1/users/{u_id}", json={"full_name": "Ops Lead User"}, headers=headers).status_code == 200
    assert api_client.get("/api/v1/users", headers=headers).json()["total"] >= 2

    # Categories & Brands update/delete
    cat = api_client.post("/api/v1/categories", json={"code": "C-COV", "name": "Cov Cat"}, headers=headers).json()
    assert api_client.patch(f"/api/v1/categories/{cat['id']}", json={"name": "Cov Cat 2"}, headers=headers).status_code == 200
    assert api_client.delete(f"/api/v1/categories/{cat['id']}", headers=headers).status_code == 204

    brand = api_client.post("/api/v1/brands", json={"code": "B-COV", "name": "Cov Brand"}, headers=headers).json()
    assert api_client.patch(f"/api/v1/brands/{brand['id']}", json={"country": "UK"}, headers=headers).status_code == 200
    assert api_client.delete(f"/api/v1/brands/{brand['id']}", headers=headers).status_code == 204

    # Suppliers & Customers update/get/delete
    sup = api_client.post("/api/v1/suppliers", json={"code": "S-COV", "name": "Cov Sup"}, headers=headers).json()
    assert api_client.get(f"/api/v1/suppliers/{sup['id']}", headers=headers).status_code == 200
    assert api_client.patch(f"/api/v1/suppliers/{sup['id']}", json={"city": "LA"}, headers=headers).status_code == 200

    cust = api_client.post("/api/v1/customers", json={"code": "CU-COV", "name": "Cov Cust"}, headers=headers).json()
    assert api_client.get(f"/api/v1/customers/{cust['id']}", headers=headers).status_code == 200
    assert api_client.patch(f"/api/v1/customers/{cust['id']}", json={"city": "NYC"}, headers=headers).status_code == 200

    # Product, Batch, Serial, Warehouse
    prod = api_client.post(
        "/api/v1/products",
        json={"sku": "SKU-COV-01", "name": "Coverage Item", "purchase_price": "25.00", "selling_price": "50.00"},
        headers=headers,
    ).json()
    assert api_client.patch(f"/api/v1/products/{prod['id']}", json={"name": "Coverage Item Pro"}, headers=headers).status_code == 200
    assert api_client.get(f"/api/v1/products/{prod['id']}", headers=headers).status_code == 200

    whs = api_client.get("/api/v1/warehouses", headers=headers).json()
    wh_id = whs[0]["id"]

    batch = api_client.post(
        "/api/v1/inventory/batches",
        json={
            "product_id": prod["id"],
            "warehouse_id": wh_id,
            "batch_number": "BATCH-COV-1",
            "expiry_date": (date.today() + timedelta(days=10)).isoformat(),
            "initial_quantity": 20,
            "unit_cost": "25.00",
        },
        headers=headers,
    )
    assert batch.status_code == 201
    assert len(api_client.get("/api/v1/inventory/batches/expiring?days=30", headers=headers).json()) >= 1
    assert api_client.get("/api/v1/inventory/batches", headers=headers).json()["total"] >= 1

    serial = api_client.post(
        "/api/v1/inventory/serials",
        json={"product_id": prod["id"], "warehouse_id": wh_id, "serial_number": "SN-COV-001"},
        headers=headers,
    )
    assert serial.status_code == 201
    assert api_client.get("/api/v1/inventory/serials", headers=headers).json()["total"] >= 1

    # PO Approve, Cancel, Payment, Invoice
    po = api_client.post(
        "/api/v1/purchases/orders",
        json={
            "supplier_id": sup["id"],
            "warehouse_id": wh_id,
            "items": [{"product_id": prod["id"], "quantity_ordered": 10, "unit_cost": "25.00"}],
        },
        headers=headers,
    ).json()
    assert api_client.get(f"/api/v1/purchases/orders/{po['id']}", headers=headers).status_code == 200
    assert api_client.post(f"/api/v1/purchases/orders/{po['id']}/approve", headers=headers).status_code == 200
    p_inv = api_client.post(f"/api/v1/invoices/from-purchase/{po['id']}", headers=headers).json()
    assert api_client.post(
        "/api/v1/purchases/payments",
        json={"supplier_id": sup["id"], "purchase_order_id": po["id"], "invoice_id": p_inv["id"], "amount": "100.00"},
        headers=headers,
    ).status_code == 201
    assert api_client.get("/api/v1/purchases/payments", headers=headers).json()["total"] >= 1

    # SO, Invoice, PDF, Payment, Return
    so = api_client.post(
        "/api/v1/sales/orders",
        json={
            "customer_id": cust["id"],
            "warehouse_id": wh_id,
            "items": [{"product_id": prod["id"], "quantity_ordered": 4}],
        },
        headers=headers,
    ).json()
    assert api_client.get(f"/api/v1/sales/orders/{so['id']}", headers=headers).status_code == 200
    s_inv = api_client.post(f"/api/v1/invoices/from-sales/{so['id']}", headers=headers).json()
    assert api_client.get(f"/api/v1/invoices/{s_inv['id']}", headers=headers).status_code == 200
    assert api_client.get(f"/api/v1/invoices/{s_inv['id']}/pdf", headers=headers).content.startswith(b"%PDF")
    assert api_client.post(
        "/api/v1/sales/payments",
        json={"customer_id": cust["id"], "sales_order_id": so["id"], "invoice_id": s_inv["id"], "amount": "200.00"},
        headers=headers,
    ).status_code == 201
    assert api_client.get("/api/v1/sales/payments", headers=headers).json()["total"] >= 1
    assert api_client.post(
        "/api/v1/sales/returns",
        json={
            "return_type": "customer_return",
            "product_id": prod["id"],
            "warehouse_id": wh_id,
            "quantity": 1,
            "reason": "Defective unit",
        },
        headers=headers,
    ).status_code == 201
    assert api_client.get("/api/v1/sales/returns", headers=headers).json()["total"] >= 1

    # Analytics & Reports endpoints
    assert api_client.get("/api/v1/analytics/reorder-suggestions", headers=headers).status_code == 200
    assert api_client.get("/api/v1/analytics/dead-stock", headers=headers).status_code == 200
    assert api_client.get(f"/api/v1/analytics/forecast/{prod['id']}", headers=headers).status_code == 200
    assert api_client.get("/api/v1/analytics/profitability", headers=headers).status_code == 200
    assert api_client.get("/api/v1/analytics/supplier-performance", headers=headers).status_code == 200
    assert api_client.get("/api/v1/analytics/valuation", headers=headers).status_code == 200
    assert api_client.get("/api/v1/analytics/monthly-trends", headers=headers).status_code == 200
    assert api_client.get("/api/v1/analytics/category-distribution", headers=headers).status_code == 200

    assert api_client.get("/api/v1/reports/types", headers=headers).status_code == 200
    assert api_client.get("/api/v1/reports/preview/daily_inventory", headers=headers).status_code == 200
    assert api_client.get("/api/v1/reports/history", headers=headers).status_code == 200
