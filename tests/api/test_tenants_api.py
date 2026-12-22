"""API integration tests for Multi-Tenant and Branch Operations endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_tenants_and_branch_operations_api(api_client: TestClient) -> None:
    """Verify tenant CRUD, suspension, quota inspection, and branch P&L/budget endpoints."""
    headers = _auth(api_client)

    org = api_client.post(
        "/api/v1/tenants",
        json={
            "code": "TEN-01",
            "name": "Enterprise Tenant One",
            "slug": "enterprise-one",
            "plan_tier": "enterprise",
            "contact_email": "admin@enterpriseone.com",
        },
        headers=headers,
    )
    assert org.status_code == 201
    org_id = org.json()["id"]

    assert len(api_client.get("/api/v1/tenants", headers=headers).json()) == 1
    assert api_client.patch(f"/api/v1/tenants/{org_id}", json={"max_users": 250}, headers=headers).status_code == 200

    branches = api_client.get("/api/v1/branches", headers=headers).json()
    br_id = branches[0]["id"]
    assert api_client.post(f"/api/v1/tenants/{org_id}/branches/{br_id}", headers=headers).status_code == 201
    assert api_client.get(f"/api/v1/tenants/{org_id}/quotas", headers=headers).json()["branches_count"] == 1

    assert api_client.post(f"/api/v1/tenants/{org_id}/suspend?reason=Audit", headers=headers).json()["is_suspended"] is True
    assert api_client.post(f"/api/v1/tenants/{org_id}/activate", headers=headers).json()["is_suspended"] is False

    budget = api_client.post(
        f"/api/v1/branches/{br_id}/budgets",
        json={"fiscal_period": "2026-12", "allocated_budget": "25000.00"},
        headers=headers,
    )
    assert budget.status_code == 201
    assert len(api_client.get(f"/api/v1/branches/{br_id}/budgets", headers=headers).json()) == 1
    assert api_client.get(f"/api/v1/branches/{br_id}/pnl", headers=headers).status_code == 200
    assert len(api_client.get("/api/v1/branches/pnl/comparison", headers=headers).json()) >= 1
