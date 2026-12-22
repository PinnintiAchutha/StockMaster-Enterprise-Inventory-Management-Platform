"""Pydantic v2 schemas for Financial Reconciliation and Employee Activity Monitoring."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class JournalPairCreate(BaseModel):
    """Payload to post a balanced debit/credit journal pair."""

    entry_date: date | None = None
    debit_account_code: str = Field(min_length=2, max_length=32)
    debit_account_name: str = Field(min_length=2, max_length=120)
    credit_account_code: str = Field(min_length=2, max_length=32)
    credit_account_name: str = Field(min_length=2, max_length=120)
    amount: Decimal = Field(gt=Decimal("0"))
    reference_type: str | None = None
    reference_number: str | None = None
    notes: str | None = None


class JournalEntryResponse(BaseModel):
    """Journal entry response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    entry_number: str
    entry_date: date
    account_code: str
    account_name: str
    debit_amount: Decimal
    credit_amount: Decimal
    reference_number: str | None = None
    notes: str | None = None


class FinancialReconciliationRequest(BaseModel):
    """Parameters for running a financial reconciliation."""

    period_start: date
    period_end: date


class FinancialReconciliationResponse(BaseModel):
    """Financial reconciliation run summary."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    run_number: str
    period_start: date
    period_end: date
    total_ar_invoiced: Decimal
    total_ar_collected: Decimal
    total_ap_invoiced: Decimal
    total_ap_paid: Decimal
    inventory_asset_value: Decimal
    journal_imbalance: Decimal
    status: str
    executed_at: datetime
