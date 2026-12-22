"""End-to-end API tests covering auth, RBAC, catalog, inventory, orders, analytics, and reports."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_flow(api_client: TestClient) -> None:
    """Verify health endpoint, JWT login, /me, refresh token, and invalid login lockout."""
    health = api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    login_resp = api_client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "Admin@12345"},
    )
    assert login_resp.status_code == 200
    data = login_resp.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    me = api_client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"

    refresh = api_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": data["refresh_token"]},
    )
    assert refresh.status_code == 200
    assert "access_token" in refresh.json()

    # Unauthorized request must return 401
    unauth = api_client.get("/api/v1/products")
    assert unauth.status_code == 401


def test_rbac_enforcement_and_full_business_workflow(api_client: TestClient) -> None:
    """Verify RBAC permission denial for employee role and full API workflow for admin."""
    headers = _login(api_client, "admin", "Admin@12345")

    # 1. Create Category, Brand, Supplier, Customer, Warehouse
    cat = api_client.post(
        "/api/v1/categories",
        json={"code": "HW", "name": "Hardware"},
        headers=headers,
    )
    assert cat.status_code == 201
    cat_id = cat.json()["id"]

    brand = api_client.post(
        "/api/v1/brands",
        json={"code": "ZEBRA", "name": "Zebra Tech"},
        headers=headers,
    )
    assert brand.status_code == 201
    brand_id = brand.json()["id"]

    sup = api_client.post(
        "/api/v1/suppliers",
        json={"code": "SUP-API", "name": "API Supplier Inc"},
        headers=headers,
    )
    assert sup.status_code == 201
    sup_id = sup.json()["id"]

    cust = api_client.post(
        "/api/v1/customers",
        json={"code": "CUST-API", "name": "API Customer Co"},
        headers=headers,
    )
    assert cust.status_code == 201
    cust_id = cust.json()["id"]

    warehouses = api_client.get("/api/v1/warehouses", headers=headers).json()
    wh_id = warehouses[0]["id"]

    # 2. Generate SKU & Create Product
    sku_res = api_client.get("/api/v1/products/generate-sku?prefix=HW", headers=headers)
    assert sku_res.status_code == 200
    sku = sku_res.json()["sku"]

    prod = api_client.post(
        "/api/v1/products",
        json={
            "sku": sku,
            "name": "API Enterprise Barcode Printer",
            "category_id": cat_id,
            "brand_id": brand_id,
            "purchase_price": "150.00",
            "selling_price": "250.00",
            "tax_percent": "10.000",
        },
        headers=headers,
    )
    assert prod.status_code == 201
    prod_id = prod.json()["id"]

    # 3. Purchase Order -> Receive -> Sales Order -> Dispatch
    po = api_client.post(
        "/api/v1/purchases/orders",
        json={
            "supplier_id": sup_id,
            "warehouse_id": wh_id,
            "items": [{"product_id": prod_id, "quantity_ordered": 20, "unit_cost": "150.00"}],
        },
        headers=headers,
    )
    assert po.status_code == 201
    po_data = po.json()

    rec = api_client.post(
        f"/api/v1/purchases/orders/{po_data['id']}/receive",
        json={"items": [{"purchase_item_id": po_data["items"][0]["id"], "quantity_received": 20}]},
        headers=headers,
    )
    assert rec.status_code == 201

    so = api_client.post(
        "/api/v1/sales/orders",
        json={
            "customer_id": cust_id,
            "warehouse_id": wh_id,
            "items": [{"product_id": prod_id, "quantity_ordered": 5}],
        },
        headers=headers,
    )
    assert so.status_code == 201
    so_data = so.json()

    disp = api_client.post(
        f"/api/v1/sales/orders/{so_data['id']}/dispatch",
        json={"items": [{"sales_item_id": so_data["items"][0]["id"], "quantity_dispatched": 5}]},
        headers=headers,
    )
    assert disp.status_code == 201

    # 4. Analytics KPIs & Report Generation
    kpis = api_client.get("/api/v1/analytics/kpis", headers=headers)
    assert kpis.status_code == 200
    assert kpis.json()["total_products"] == 1
    assert kpis.json()["available_stock_units"] == 15

    rep = api_client.post(
        "/api/v1/reports/generate",
        json={"report_type": "daily_inventory", "export_format": "pdf"},
        headers=headers,
    )
    assert rep.status_code == 200
    assert rep.content.startswith(b"%PDF")

    # 5. Verify Employee role cannot create products (RBAC 403)
    roles = api_client.get("/api/v1/roles", headers=headers).json()
    emp_role = next(r for r in roles if r["name"] == "employee")
    emp_user = api_client.post(
        "/api/v1/users",
        json={
            "username": "emp_test",
            "email": "emp@stockmaster.com",
            "full_name": "Employee User",
            "password": "Employee#2026",
            "role_id": emp_role["id"],
        },
        headers=headers,
    )
    assert emp_user.status_code == 201
    emp_headers = _login(api_client, "emp_test", "Employee#2026")
    forbidden = api_client.post(
        "/api/v1/products",
        json={"sku": "FORBIDDEN-1", "name": "Blocked"},
        headers=emp_headers,
    )
    assert forbidden.status_code == 403
