"""Unit and API tests for Department Purchase Budgets & Customer Credit Management."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.models import Customer
from stockmaster.services.operations_p4_service import (
    CreditLimitUpdate,
    CustomerCreditManagementService,
    DeptBudgetCreate,
    PurchaseBudgetService,
)


def test_purchase_budgets_and_credit_reviews(db_session: Session) -> None:
    """Verify department budget encumbrance/spend and customer credit limit reviews."""
    b_svc = PurchaseBudgetService(db_session)
    b = b_svc.upsert_budget(
        DeptBudgetCreate(
            department_code="IT-OPS",
            department_name="IT Operations",
            fiscal_period="2026-Q4",
            budget_limit=Decimal("10000.00"),
        )
    )
    assert b.available_budget == Decimal("10000.00")

    b = b_svc.encumber_amount(b.id, Decimal("4000.00"))
    assert b.available_budget == Decimal("6000.00")

    with pytest.raises(BusinessRuleError):
        b_svc.encumber_amount(b.id, Decimal("7000.00"))

    b = b_svc.convert_encumbrance_to_spend(b.id, Decimal("4000.00"))
    assert b.encumbered_amount == Decimal("0.00")
    assert b.spent_amount == Decimal("4000.00")

    cust = Customer(
        code="CUST-CR4",
        name="Credit Review Corp",
        credit_limit=Decimal("5000.00"),
        outstanding_balance=Decimal("2500.00"),
    )
    db_session.add(cust)
    db_session.commit()

    cr_svc = CustomerCreditManagementService(db_session)
    rev = cr_svc.review_customer_credit(
        cust.id,
        CreditLimitUpdate(new_limit=Decimal("10000.00"), risk_grade="A", review_notes="Approved increase"),
    )
    assert rev.previous_limit == Decimal("5000.00")
    assert rev.new_limit == Decimal("10000.00")

    exp = cr_svc.get_exposure_summary()
    assert exp[0]["credit_utilization_pct"] == 25.0


def test_operations_p4_api(api_client: TestClient) -> None:
    """Verify /operations-p4 purchase-budgets and customer credit endpoints."""
    tok = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin@12345"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    b = api_client.post(
        "/api/v1/operations-p4/purchase-budgets",
        json={"department_code": "OPS", "department_name": "Operations", "fiscal_period": "2026-12", "budget_limit": "5000.00"},
        headers=headers,
    ).json()
    assert len(api_client.get("/api/v1/operations-p4/purchase-budgets", headers=headers).json()) == 1
    assert api_client.post(f"/api/v1/operations-p4/purchase-budgets/{b['id']}/encumber?amount=1000", headers=headers).status_code == 200
    assert api_client.post(f"/api/v1/operations-p4/purchase-budgets/{b['id']}/spend?amount=1000", headers=headers).status_code == 200

    cust_id = api_client.post("/api/v1/customers", json={"code": "C-CR4", "name": "CR4 Cust"}, headers=headers).json()["id"]
    assert api_client.post(
        f"/api/v1/operations-p4/customers/{cust_id}/credit-review",
        json={"new_limit": "15000.00", "risk_grade": "A"},
        headers=headers,
    ).status_code == 201
    assert len(api_client.get("/api/v1/operations-p4/customers/credit-exposure", headers=headers).json()) >= 1
