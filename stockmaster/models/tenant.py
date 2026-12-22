"""Multi-tenant Organization and Branch Operations ORM models."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import ActiveStatusMixin, SoftDeleteMixin, TimestampMixin


class Organization(Base, TimestampMixin, ActiveStatusMixin, SoftDeleteMixin):
    """Multi-tenant enterprise organization with resource quotas."""

    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    plan_tier: Mapped[str] = mapped_column(String(32), default="enterprise", nullable=False)
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    primary_currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    max_users: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    max_warehouses: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    max_products: Mapped[int] = mapped_column(Integer, default=50000, nullable=False)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    suspension_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(180), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class TenantBranchLink(Base, TimestampMixin):
    """Associates branches with a parent tenant organization."""

    __tablename__ = "tenant_branch_links"
    __table_args__ = (UniqueConstraint("organization_id", "branch_id", name="uq_org_branch"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    branch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("branches.id", ondelete="CASCADE"), nullable=False, index=True
    )


class BranchBudget(Base, TimestampMixin):
    """Monthly/annual procurement and operational budget per branch."""

    __tablename__ = "branch_budgets"
    __table_args__ = (UniqueConstraint("branch_id", "fiscal_period", name="uq_branch_fiscal_period"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    branch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("branches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fiscal_period: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    allocated_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    actual_spend: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def remaining_budget(self) -> Decimal:
        """Return remaining unspent budget for the fiscal period."""
        return max(Decimal("0.00"), self.allocated_budget - self.actual_spend)

    @property
    def utilization_percent(self) -> float:
        """Return percentage of allocated budget consumed."""
        if self.allocated_budget <= Decimal("0.00"):
            return 0.0
        return round((float(self.actual_spend) / float(self.allocated_budget)) * 100.0, 2)
