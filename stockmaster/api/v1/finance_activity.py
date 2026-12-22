"""Financial Reconciliation and Employee Activity Monitoring API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.schemas.finance_activity import (
    FinancialReconciliationRequest,
    FinancialReconciliationResponse,
    JournalEntryResponse,
    JournalPairCreate,
)
from stockmaster.services.employee_activity_service import EmployeeActivityService
from stockmaster.services.financial_reconciliation_service import FinancialReconciliationService

router = APIRouter(prefix="/finance", tags=["Financial Reconciliation & Monitoring"])


@router.post("/journal", response_model=list[JournalEntryResponse], status_code=201)
def post_journal_pair(
    payload: JournalPairCreate,
    actor: User = Depends(require_permission("invoices:write")),
    db: Session = Depends(get_db),
) -> list[JournalEntryResponse]:
    """Post a balanced double-entry debit/credit journal pair."""
    entries = FinancialReconciliationService(db).post_journal_pair(payload, actor=actor)
    return [JournalEntryResponse.model_validate(e) for e in entries]


@router.get("/trial-balance")
def get_trial_balance(
    _actor: User = Depends(require_permission("invoices:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return GL trial balance across all accounts."""
    return FinancialReconciliationService(db).get_trial_balance()


@router.post("/reconcile", response_model=FinancialReconciliationResponse, status_code=201)
def run_financial_reconciliation(
    payload: FinancialReconciliationRequest,
    actor: User = Depends(require_permission("invoices:write")),
    db: Session = Depends(get_db),
) -> FinancialReconciliationResponse:
    """Run AR, AP, Inventory, and Journal reconciliation for a date range."""
    return FinancialReconciliationResponse.model_validate(
        FinancialReconciliationService(db).run_reconciliation(payload, actor=actor)
    )


@router.get("/employee-activity")
def get_employee_activity(
    lookback_days: int = Query(30, ge=1, le=365),
    _actor: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return per-employee activity metrics and anomaly risk flags."""
    return EmployeeActivityService(db).get_activity_summary(lookback_days=lookback_days)
