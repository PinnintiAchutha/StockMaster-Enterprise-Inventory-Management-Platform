"""Security tests: account lockout, JWT tampering, RBAC enforcement, and filename sanitization."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from stockmaster.core.exceptions import AuthenticationError, ValidationError
from stockmaster.core.security import decode_token
from stockmaster.core.validators import sanitize_upload_filename


def test_account_lockout_and_admin_unlock(api_client: TestClient) -> None:
    """Verify 5 failed logins lock an account and admin unlock restores access."""
    admin_login = api_client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "Admin@12345"},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    roles = api_client.get("/api/v1/roles", headers=admin_headers).json()
    mgr_role = next(r for r in roles if r["name"] == "inventory_manager")

    created = api_client.post(
        "/api/v1/users",
        json={
            "username": "locktest",
            "email": "locktest@stockmaster.com",
            "full_name": "Lock Test User",
            "password": "LockUser#2026",
            "role_id": mgr_role["id"],
        },
        headers=admin_headers,
    )
    assert created.status_code == 201
    user_id = created.json()["id"]

    for _ in range(5):
        bad = api_client.post(
            "/api/v1/auth/login",
            json={"username": "locktest", "password": "WrongPassword#1"},
        )
        assert bad.status_code == 401

    locked_attempt = api_client.post(
        "/api/v1/auth/login",
        json={"username": "locktest", "password": "LockUser#2026"},
    )
    assert locked_attempt.status_code == 401
    assert "locked" in locked_attempt.json()["message"].lower()

    unlocked = api_client.post(f"/api/v1/users/{user_id}/unlock", headers=admin_headers)
    assert unlocked.status_code == 200

    ok_login = api_client.post(
        "/api/v1/auth/login",
        json={"username": "locktest", "password": "LockUser#2026"},
    )
    assert ok_login.status_code == 200


def test_jwt_tampering_and_upload_sanitization() -> None:
    """Verify tampered JWT tokens are rejected and path traversal filenames are neutralized."""
    with pytest.raises(AuthenticationError):
        decode_token("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.invalid_sig")

    safe = sanitize_upload_filename("../../../etc/passwd.png")
    assert "/" not in safe and "\\" not in safe and ".." not in safe
    assert safe.endswith(".png")

    with pytest.raises(ValidationError):
        sanitize_upload_filename("shell.py")
