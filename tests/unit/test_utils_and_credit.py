"""Unit tests for formatters, credit control limits, and AR aging buckets."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.constants import InvoiceStatus, InvoiceType
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.models import Customer, Invoice
from stockmaster.services.automation.credit_control import CreditControlService
from stockmaster.utils.formatters import format_currency, format_date, format_percent


def test_formatters_output() -> None:
    """Verify currency, date, and percentage formatting helpers."""
    assert format_currency(1250.5, "USD") == "$1,250.50"
    assert format_currency(99, "EUR") == "€99.00"
    assert format_date(None) == "—"
    assert format_date(date(2026, 12, 22)) == "2026-12-22"
    assert format_percent(12.3456) == "12.35%"


def test_credit_control_limits_and_aging_buckets(db_session: Session) -> None:
    """Verify credit limit enforcement and overdue invoice aging buckets."""
    cust = Customer(
        code="CUST-CR",
        name="Credit Limited Corp",
        credit_limit=Decimal("1000.00"),
        outstanding_balance=Decimal("700.00"),
    )
    db_session.add(cust)
    db_session.flush()

    svc = CreditControlService(db_session)
    ok = svc.validate_order_credit(cust.id, Decimal("250.00"))
    assert ok["approved"] is True

    with pytest.raises(BusinessRuleError):
        svc.validate_order_credit(cust.id, Decimal("400.00"))

    today = date.today()
    for idx, days_ago in enumerate([0, 15, 45, 75, 120]):
        db_session.add(
            Invoice(
                invoice_number=f"INV-AGE-{idx}",
                invoice_type=InvoiceType.SALES.value,
                status=InvoiceStatus.ISSUED.value,
                customer_id=cust.id,
                issue_date=today - timedelta(days=days_ago + 10),
                due_date=today - timedelta(days=days_ago),
                subtotal=Decimal("100.00"),
                total_amount=Decimal("100.00"),
                amount_paid=Decimal("0.00"),
            )
        )
    db_session.commit()

    aging = svc.get_receivables_aging()
    assert aging["current"] == 100.0
    assert aging["1_30_days"] == 100.0
    assert aging["31_60_days"] == 100.0
    assert aging["61_90_days"] == 100.0
    assert aging["90_plus_days"] == 100.0
