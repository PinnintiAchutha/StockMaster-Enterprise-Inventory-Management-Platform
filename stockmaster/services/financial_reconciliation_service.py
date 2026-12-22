"""Financial Reconciliation & GL-Lite Journal Service."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.constants import InvoiceStatus, InvoiceType
from stockmaster.models import CustomerPayment, InventoryItem, Invoice, SupplierPayment, User
from stockmaster.models.finance_activity import FinancialJournalEntry, FinancialReconciliationRun
from stockmaster.schemas.finance_activity import FinancialReconciliationRequest, JournalPairCreate


class FinancialReconciliationService:
    """Posts balanced journal entries and reconciles AR, AP, and Inventory Asset subledgers."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def post_journal_pair(
        self,
        payload: JournalPairCreate,
        *,
        actor: User | None = None,
    ) -> list[FinancialJournalEntry]:
        """Post a balanced double-entry debit and credit pair."""
        entry_num = self._gen_number("JRN")
        e_date = payload.entry_date or date.today()
        debit = FinancialJournalEntry(
            entry_number=entry_num,
            entry_date=e_date,
            account_code=payload.debit_account_code.strip().upper(),
            account_name=payload.debit_account_name.strip(),
            debit_amount=payload.amount,
            credit_amount=Decimal("0.00"),
            reference_type=payload.reference_type,
            reference_number=payload.reference_number,
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        credit = FinancialJournalEntry(
            entry_number=entry_num,
            entry_date=e_date,
            account_code=payload.credit_account_code.strip().upper(),
            account_name=payload.credit_account_name.strip(),
            debit_amount=Decimal("0.00"),
            credit_amount=payload.amount,
            reference_type=payload.reference_type,
            reference_number=payload.reference_number,
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        self.db.add_all([debit, credit])
        self.db.commit()
        self.db.refresh(debit)
        self.db.refresh(credit)
        return [debit, credit]

    def get_trial_balance(self) -> list[dict[str, Any]]:
        """Aggregate total debits, credits, and net balance per GL account code."""
        entries = list(self.db.execute(select(FinancialJournalEntry)).scalars().all())
        by_acc: dict[str, dict[str, Any]] = {}
        for e in entries:
            rec = by_acc.setdefault(
                e.account_code,
                {"account_code": e.account_code, "account_name": e.account_name, "debits": Decimal("0.00"), "credits": Decimal("0.00")},
            )
            rec["debits"] += e.debit_amount
            rec["credits"] += e.credit_amount

        return [
            {
                "account_code": k,
                "account_name": v["account_name"],
                "total_debits": float(round(v["debits"], 2)),
                "total_credits": float(round(v["credits"], 2)),
                "net_balance": float(round(v["debits"] - v["credits"], 2)),
            }
            for k, v in sorted(by_acc.items())
        ]

    def run_reconciliation(
        self,
        payload: FinancialReconciliationRequest,
        *,
        actor: User | None = None,
    ) -> FinancialReconciliationRun:
        """Reconcile AR, AP, Inventory Asset Value, and Journal Debits vs Credits."""
        ar_invoiced = self.db.execute(
            select(func.coalesce(func.sum(Invoice.total_amount), 0)).where(
                Invoice.invoice_type == InvoiceType.SALES.value,
                Invoice.status != InvoiceStatus.VOID.value,
                Invoice.issue_date >= payload.period_start,
                Invoice.issue_date <= payload.period_end,
            )
        ).scalar_one()

        ar_collected = self.db.execute(
            select(func.coalesce(func.sum(CustomerPayment.amount), 0)).where(
                CustomerPayment.payment_date >= payload.period_start,
                CustomerPayment.payment_date <= payload.period_end,
            )
        ).scalar_one()

        ap_invoiced = self.db.execute(
            select(func.coalesce(func.sum(Invoice.total_amount), 0)).where(
                Invoice.invoice_type == InvoiceType.PURCHASE.value,
                Invoice.status != InvoiceStatus.VOID.value,
                Invoice.issue_date >= payload.period_start,
                Invoice.issue_date <= payload.period_end,
            )
        ).scalar_one()

        ap_paid = self.db.execute(
            select(func.coalesce(func.sum(SupplierPayment.amount), 0)).where(
                SupplierPayment.payment_date >= payload.period_start,
                SupplierPayment.payment_date <= payload.period_end,
            )
        ).scalar_one()

        inv_items = list(self.db.execute(select(InventoryItem)).scalars().all())
        inv_asset = round(sum((i.stock_value for i in inv_items), Decimal("0.00")), 2)

        total_debits = self.db.execute(
            select(func.coalesce(func.sum(FinancialJournalEntry.debit_amount), 0))
        ).scalar_one()
        total_credits = self.db.execute(
            select(func.coalesce(func.sum(FinancialJournalEntry.credit_amount), 0))
        ).scalar_one()
        imbalance = round(Decimal(str(total_debits)) - Decimal(str(total_credits)), 2)

        run = FinancialReconciliationRun(
            run_number=self._gen_number("FREC"),
            period_start=payload.period_start,
            period_end=payload.period_end,
            total_ar_invoiced=Decimal(str(round(float(ar_invoiced), 2))),
            total_ar_collected=Decimal(str(round(float(ar_collected), 2))),
            total_ap_invoiced=Decimal(str(round(float(ap_invoiced), 2))),
            total_ap_paid=Decimal(str(round(float(ap_paid), 2))),
            inventory_asset_value=inv_asset,
            journal_imbalance=imbalance,
            status="balanced" if imbalance == Decimal("0.00") else "discrepancy_detected",
            created_by=actor.id if actor else None,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run
