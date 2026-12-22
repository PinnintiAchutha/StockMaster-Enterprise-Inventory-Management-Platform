"""Unit and API tests for FinancialReconciliationService and EmployeeActivityService."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.db.seed import seed_sample_data
from stockmaster.models import User
from stockmaster.schemas.finance_activity import FinancialReconciliationRequest, JournalPairCreate
from stockmaster.services.employee_activity_service import EmployeeActivityService
from stockmaster.services.financial_reconciliation_service import FinancialReconciliationService


def test_financial_reconciliation_and_employee_monitoring(db_session: Session) -> None:
    """Verify balanced journal entries, trial balance, reconciliation run, and activity metrics."""
    seed_sample_data(db_session)
    admin = db_session.query(User).filter_by(username="admin").one()

    fin = FinancialReconciliationService(db_session)
    entries = fin.post_journal_pair(
        JournalPairCreate(
            debit_account_code="1200",
            debit_account_name="Inventory Asset",
            credit_account_code="2000",
            credit_account_name="Accounts Payable",
            amount=Decimal("5000.00"),
            reference_number="PO-FIN-1",
        ),
        actor=admin,
    )
    assert len(entries) == 2

    tb = fin.get_trial_balance()
    assert len(tb) == 2

    run = fin.run_reconciliation(
        FinancialReconciliationRequest(
            period_start=date.today() - timedelta(days=30),
            period_end=date.today(),
        ),
        actor=admin,
    )
    assert run.status == "balanced"
    assert run.journal_imbalance == Decimal("0.00")
    assert run.inventory_asset_value > Decimal("0.00")

    activity = EmployeeActivityService(db_session).get_activity_summary(lookback_days=30)
    assert len(activity) >= 1


def test_finance_activity_api(api_client: TestClient) -> None:
    """Verify /finance/journal, /trial-balance, /reconcile, and /employee-activity endpoints."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    jrn = api_client.post(
        "/api/v1/finance/journal",
        json={
            "debit_account_code": "1000",
            "debit_account_name": "Cash",
            "credit_account_code": "4000",
            "credit_account_name": "Sales Revenue",
            "amount": "1200.00",
        },
        headers=headers,
    )
    assert jrn.status_code == 201
    assert len(api_client.get("/api/v1/finance/trial-balance", headers=headers).json()) == 2

    rec = api_client.post(
        "/api/v1/finance/reconcile",
        json={
            "period_start": (date.today() - timedelta(days=7)).isoformat(),
            "period_end": date.today().isoformat(),
        },
        headers=headers,
    )
    assert rec.status_code == 201
    assert rec.json()["status"] == "balanced"

    act = api_client.get("/api/v1/finance/employee-activity", headers=headers)
    assert act.status_code == 200
    assert len(act.json()) >= 1
