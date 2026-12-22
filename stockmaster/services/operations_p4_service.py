"""Department Purchase Budget & Customer Credit Management Services."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models import User
from stockmaster.models.procurement_budget import CustomerCreditReview, DepartmentPurchaseBudget
from stockmaster.repositories.partner_repo import CustomerRepository


class DeptBudgetCreate(BaseModel):
    """Payload to create or update a department purchase budget."""

    department_code: str = Field(min_length=2, max_length=32)
    department_name: str = Field(min_length=2, max_length=120)
    fiscal_period: str = Field(min_length=4, max_length=16)
    budget_limit: Decimal = Field(gt=Decimal("0"))
    notes: str | None = None


class DeptBudgetResponse(BaseModel):
    """Department purchase budget response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    department_code: str
    department_name: str
    fiscal_period: str
    budget_limit: Decimal
    encumbered_amount: Decimal
    spent_amount: Decimal
    available_budget: Decimal


class CreditLimitUpdate(BaseModel):
    """Payload to review and update a customer's credit limit and hold status."""

    new_limit: Decimal = Field(ge=Decimal("0"))
    is_credit_hold: bool = False
    risk_grade: str = Field(default="A", pattern="^(A|B|C|D)$")
    review_notes: str | None = None


class CreditReviewResponse(BaseModel):
    """Customer credit review response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    previous_limit: Decimal
    new_limit: Decimal
    is_credit_hold: bool
    risk_grade: str
    review_notes: str | None = None


class PurchaseBudgetService:
    """Manages department procurement budgets, encumbrances, and spend conversion."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_budget(
        self,
        payload: DeptBudgetCreate,
        *,
        actor: User | None = None,
    ) -> DepartmentPurchaseBudget:
        """Create or update a department purchase budget."""
        dept_code = payload.department_code.strip().upper()
        period = payload.fiscal_period.strip().upper()
        budget = self.db.execute(
            select(DepartmentPurchaseBudget).where(
                DepartmentPurchaseBudget.department_code == dept_code,
                DepartmentPurchaseBudget.fiscal_period == period,
            )
        ).scalar_one_or_none()
        if budget is None:
            budget = DepartmentPurchaseBudget(
                department_code=dept_code,
                department_name=payload.department_name.strip(),
                fiscal_period=period,
                budget_limit=payload.budget_limit,
                notes=payload.notes,
                created_by=actor.id if actor else None,
            )
            self.db.add(budget)
        else:
            budget.budget_limit = payload.budget_limit
            budget.department_name = payload.department_name.strip()
            if payload.notes is not None:
                budget.notes = payload.notes

        self.db.commit()
        self.db.refresh(budget)
        return budget

    def encumber_amount(self, budget_id: int, amount: Decimal) -> DepartmentPurchaseBudget:
        """Reserve budget funds when a PO is submitted/approved."""
        budget = self.db.execute(
            select(DepartmentPurchaseBudget).where(DepartmentPurchaseBudget.id == budget_id)
        ).scalar_one_or_none()
        if budget is None:
            raise NotFoundError(f"Purchase budget #{budget_id} not found.")
        if amount > budget.available_budget:
            raise BusinessRuleError(
                f"PO amount ${float(amount):,.2f} exceeds available budget ${float(budget.available_budget):,.2f}."
            )
        budget.encumbered_amount += amount
        self.db.commit()
        self.db.refresh(budget)
        return budget

    def convert_encumbrance_to_spend(self, budget_id: int, amount: Decimal) -> DepartmentPurchaseBudget:
        """Convert encumbered funds to actual spend when goods/invoices are finalized."""
        budget = self.db.execute(
            select(DepartmentPurchaseBudget).where(DepartmentPurchaseBudget.id == budget_id)
        ).scalar_one_or_none()
        if budget is None:
            raise NotFoundError(f"Purchase budget #{budget_id} not found.")
        release = min(amount, budget.encumbered_amount)
        budget.encumbered_amount -= release
        budget.spent_amount += amount
        self.db.commit()
        self.db.refresh(budget)
        return budget


class CustomerCreditManagementService:
    """Manages customer credit limit reviews, holds, and exposure summaries."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.cust_repo = CustomerRepository(db)

    def review_customer_credit(
        self,
        customer_id: int,
        payload: CreditLimitUpdate,
        *,
        actor: User | None = None,
    ) -> CustomerCreditReview:
        """Update customer credit limit and log a formal credit review record."""
        cust = self.cust_repo.get_or_404(customer_id)
        prev = cust.credit_limit
        cust.credit_limit = payload.new_limit

        review = CustomerCreditReview(
            customer_id=cust.id,
            previous_limit=prev,
            new_limit=payload.new_limit,
            is_credit_hold=payload.is_credit_hold,
            risk_grade=payload.risk_grade,
            review_notes=payload.review_notes,
            created_by=actor.id if actor else None,
        )
        self.db.add(review)
        self.db.commit()
        self.db.refresh(review)
        return review

    def get_exposure_summary(self) -> list[dict[str, Any]]:
        """Return credit utilization percentage and exposure for all active customers."""
        customers = self.cust_repo.list_all()
        results: list[dict[str, Any]] = []
        for c in customers:
            limit = float(c.credit_limit)
            bal = float(c.outstanding_balance)
            util_pct = round((bal / limit) * 100.0, 2) if limit > 0 else 0.0
            results.append(
                {
                    "customer_id": c.id,
                    "customer_code": c.code,
                    "customer_name": c.name,
                    "credit_limit": round(limit, 2),
                    "outstanding_balance": round(bal, 2),
                    "credit_utilization_pct": util_pct,
                    "over_limit": limit > 0 and bal > limit,
                }
            )
        results.sort(key=lambda x: x["credit_utilization_pct"], reverse=True)
        return results
