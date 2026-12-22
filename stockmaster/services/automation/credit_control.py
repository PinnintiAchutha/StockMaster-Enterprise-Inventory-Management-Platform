"""Customer Credit Control & Partner Aging Service."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import InvoiceStatus, InvoiceType
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.models import Customer, Invoice
from stockmaster.repositories.partner_repo import CustomerRepository


class CreditControlService:
    """Enforces customer credit limits and computes AR/AP aging summaries."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.customer_repo = CustomerRepository(db)

    def validate_order_credit(self, customer_id: int, order_amount: Decimal) -> dict[str, Any]:
        """Verify whether a customer has sufficient remaining credit for a new order."""
        customer: Customer = self.customer_repo.get_or_404(customer_id)
        if customer.credit_limit <= Decimal("0.00"):
            return {"approved": True, "credit_limit": 0.0, "projected_balance": float(customer.outstanding_balance + order_amount)}

        projected = customer.outstanding_balance + order_amount
        if projected > customer.credit_limit:
            raise BusinessRuleError(
                f"Order exceeds credit limit for '{customer.name}'. "
                f"Limit: ${float(customer.credit_limit):,.2f}, Projected: ${float(projected):,.2f}."
            )
        return {
            "approved": True,
            "credit_limit": float(customer.credit_limit),
            "remaining_credit": float(customer.credit_limit - projected),
        }

    def get_receivables_aging(self) -> dict[str, Any]:
        """Bucket open sales invoices into 0-30, 31-60, 61-90, and 90+ days overdue."""
        today = date.today()
        invoices = list(
            self.db.execute(
                select(Invoice).where(
                    Invoice.invoice_type == InvoiceType.SALES.value,
                    Invoice.status.in_([InvoiceStatus.ISSUED.value, InvoiceStatus.PARTIALLY_PAID.value]),
                )
            )
            .scalars()
            .all()
        )
        buckets = {"current": 0.0, "1_30_days": 0.0, "31_60_days": 0.0, "61_90_days": 0.0, "90_plus_days": 0.0}
        for inv in invoices:
            due = float(inv.balance_due)
            if due <= 0:
                continue
            if inv.due_date is None or inv.due_date >= today:
                buckets["current"] += due
            else:
                overdue_days = (today - inv.due_date).days
                if overdue_days <= 30:
                    buckets["1_30_days"] += due
                elif overdue_days <= 60:
                    buckets["31_60_days"] += due
                elif overdue_days <= 90:
                    buckets["61_90_days"] += due
                else:
                    buckets["90_plus_days"] += due

        return {k: round(v, 2) for k, v in buckets.items()}
