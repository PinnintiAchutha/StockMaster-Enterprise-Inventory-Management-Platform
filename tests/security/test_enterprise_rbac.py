"""Security tests for RBAC across new enterprise endpoints (tenants, finance, approvals)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_rbac_blocks_employee_from_enterprise_endpoints(api_client: TestClient) -> None:
    """Verify standard employee role receives 403 on privileged tenant, finance, and approval routes."""
    admin_h = _login(api_client, "admin", "Admin@12345")
    roles = api_client.get("/api/v1/roles", headers=admin_h).json()
    emp_role = next(r for r in roles if r["name"] == "employee")

    created = api_client.post(
        "/api/v1/users",
        json={
            "username": "emp_sec2",
            "email": "emp_sec2@stockmaster.com",
            "full_name": "Employee Sec",
            "password": "EmpSec#2026",
            "role_id": emp_role["id"],
        },
        headers=admin_h,
    )
    assert created.status_code == 201
    emp_h = _login(api_client, "emp_sec2", "EmpSec#2026")

    assert api_client.get("/api/v1/tenants", headers=emp_h).status_code == 403
    assert api_client.get("/api/v1/finance/employee-activity", headers=emp_h).status_code == 403
    assert api_client.post(
        "/api/v1/procurement/policies",
        json={"name": "Blocked", "required_role": "administrator", "min_amount": "0"},
        headers=emp_h,
    ).status_code == 403
    assert api_client.post(
        "/api/v1/warehouse-ops/transfers/auto-rebalance",
        headers=emp_h,
    ).status_code == 403
