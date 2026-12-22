"""Unit and API tests for ExecutivePackService and RBACComplianceAnalyzer."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.models.audit import LoginHistory
from stockmaster.services.reporting.executive_pack_service import ExecutivePackService
from stockmaster.services.security.rbac_audit_analyzer import RBACComplianceAnalyzer


def test_executive_pack_and_excel_export(db_session: Session, tmp_path: Path) -> None:
    """Verify executive summary payload and multi-sheet Excel pack generation."""
    svc = ExecutivePackService(db_session)
    summary = svc.build_summary_payload()
    assert "quality_control" in summary
    assert "commissions" in summary
    assert "landed_cost" in summary

    out = tmp_path / "exec_pack.xlsx"
    generated = svc.export_excel_pack(output_path=out)
    assert generated.exists()
    assert generated.stat().st_size > 0


def test_rbac_compliance_analyzer_detects_failed_bursts(db_session: Session) -> None:
    """Verify failed login burst detection and security risk scoring."""
    for _ in range(4):
        db_session.add(LoginHistory(username="intruder_user", success=False, failure_reason="bad_password"))
    db_session.flush()

    report = RBACComplianceAnalyzer(db_session).analyze_security_posture(failed_window_hours=24)
    assert report["failed_logins_window"] >= 4
    assert any(b["username"] == "intruder_user" for b in report["failed_login_bursts"])
    assert report["security_risk_score"] > 0
    assert len(report["role_permission_matrix"]) >= 1


def test_executive_and_security_api(api_client: TestClient) -> None:
    """Verify /api/v1/executive endpoints end-to-end."""
    tok = api_client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    sum_resp = api_client.get("/api/v1/executive/summary", headers=headers)
    assert sum_resp.status_code == 200
    assert "purchase_budgets" in sum_resp.json()

    sec_resp = api_client.get("/api/v1/executive/security-posture", headers=headers)
    assert sec_resp.status_code == 200
    assert sec_resp.json()["posture_status"] in {"healthy", "elevated", "critical"}

    xlsx_resp = api_client.post("/api/v1/executive/export-xlsx", headers=headers)
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.json()["file_path"].endswith(".xlsx")
