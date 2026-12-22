"""Financial Reconciliation, GL-Lite Journal, and Employee Activity Monitoring ORM models."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class FinancialJournalEntry(Base, TimestampMixin, AuditUserMixin):
    """Double-entry GL-lite accounting ledger line for inventory, AR, AP, and COGS."""

    __tablename__ = "financial_journal_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_number: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    account_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    account_name: Mapped[str] = mapped_column(String(120), nullable=False)
    debit_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    credit_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    reference_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class FinancialReconciliationRun(Base, TimestampMixin, AuditUserMixin):
    """Periodic financial reconciliation comparing subledgers against orders and inventory."""

    __tablename__ = "financial_reconciliation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    total_ar_invoiced: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_ar_collected: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_ap_invoiced: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_ap_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    inventory_asset_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    journal_imbalance: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="balanced", nullable=False)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
