"""Department Purchase Budgets & Customer Credit Review ORM models."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class DepartmentPurchaseBudget(Base, TimestampMixin, AuditUserMixin):
    """Procurement budget per department/category and fiscal period with encumbrance tracking."""

    __tablename__ = "department_purchase_budgets"
    __table_args__ = (UniqueConstraint("department_code", "fiscal_period", name="uq_dept_budget_period"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    department_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    department_name: Mapped[str] = mapped_column(String(120), nullable=False)
    fiscal_period: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    budget_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    encumbered_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    spent_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def available_budget(self) -> Decimal:
        """Return remaining unencumbered and unspent budget."""
        return max(Decimal("0.00"), self.budget_limit - self.encumbered_amount - self.spent_amount)


class CustomerCreditReview(Base, TimestampMixin, AuditUserMixin):
    """Credit limit review, hold/release, and risk scoring record for a Customer."""

    __tablename__ = "customer_credit_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    new_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    is_credit_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    risk_grade: Mapped[str] = mapped_column(String(16), default="A", nullable=False)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
