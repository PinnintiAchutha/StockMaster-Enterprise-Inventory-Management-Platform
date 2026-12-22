"""Phase 4 Business Operations API: Purchase Budgets & Customer Credit Management."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.procurement_budget import DepartmentPurchaseBudget
from stockmaster.models.user import User
from stockmaster.services.operations_p4_service import (
    CreditLimitUpdate,
    CreditReviewResponse,
    CustomerCreditManagementService,
    DeptBudgetCreate,
    DeptBudgetResponse,
    PurchaseBudgetService,
)

router = APIRouter(prefix="/operations-p4", tags=["Purchase Budgets & Customer Credit"])


@router.get("/purchase-budgets", response_model=list[DeptBudgetResponse])
def list_purchase_budgets(
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> list[DeptBudgetResponse]:
    """List department purchase budgets."""
    return [
        DeptBudgetResponse.model_validate(b)
        for b in db.execute(select(DepartmentPurchaseBudget)).scalars().all()
    ]


@router.post("/purchase-budgets", response_model=DeptBudgetResponse, status_code=201)
def upsert_purchase_budget(
    payload: DeptBudgetCreate,
    actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> DeptBudgetResponse:
    """Create or update a department purchase budget."""
    return DeptBudgetResponse.model_validate(
        PurchaseBudgetService(db).upsert_budget(payload, actor=actor)
    )


@router.post("/purchase-budgets/{budget_id}/encumber", response_model=DeptBudgetResponse)
def encumber_purchase_budget(
    budget_id: int,
    amount: Decimal = Query(..., gt=Decimal("0")),
    _actor: User = Depends(require_permission("purchases:approve")),
    db: Session = Depends(get_db),
) -> DeptBudgetResponse:
    """Encumber funds from a department purchase budget."""
    return DeptBudgetResponse.model_validate(
        PurchaseBudgetService(db).encumber_amount(budget_id, amount)
    )


@router.post("/purchase-budgets/{budget_id}/spend", response_model=DeptBudgetResponse)
def convert_budget_spend(
    budget_id: int,
    amount: Decimal = Query(..., gt=Decimal("0")),
    _actor: User = Depends(require_permission("purchases:approve")),
    db: Session = Depends(get_db),
) -> DeptBudgetResponse:
    """Convert encumbered funds to actual spend."""
    return DeptBudgetResponse.model_validate(
        PurchaseBudgetService(db).convert_encumbrance_to_spend(budget_id, amount)
    )


@router.post("/customers/{customer_id}/credit-review", response_model=CreditReviewResponse, status_code=201)
def review_customer_credit(
    customer_id: int,
    payload: CreditLimitUpdate,
    actor: User = Depends(require_permission("customers:write")),
    db: Session = Depends(get_db),
) -> CreditReviewResponse:
    """Review and update a customer's credit limit and risk grade."""
    return CreditReviewResponse.model_validate(
        CustomerCreditManagementService(db).review_customer_credit(customer_id, payload, actor=actor)
    )


@router.get("/customers/credit-exposure")
def get_credit_exposure_summary(
    _actor: User = Depends(require_permission("customers:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return customer credit utilization and over-limit flags."""
    return CustomerCreditManagementService(db).get_exposure_summary()
