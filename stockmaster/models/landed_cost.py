"""Landed Cost Allocation and Offline Multi-Currency Exchange Rate ORM models."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class CurrencyRate(Base, TimestampMixin, AuditUserMixin):
    """Offline exchange rate table for multi-currency procurement and sales."""

    __tablename__ = "currency_rates"
    __table_args__ = (
        UniqueConstraint("base_currency", "quote_currency", "effective_date", name="uq_fx_pair_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    base_currency: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    quote_currency: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)


class LandedCostVoucher(Base, TimestampMixin, AuditUserMixin):
    """Freight, customs duty, insurance, and handling cost voucher for a Purchase Order."""

    __tablename__ = "landed_cost_vouchers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    voucher_number: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    purchase_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    freight_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    customs_duty: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    insurance_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    handling_fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    total_landed_overhead: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    allocation_method: Mapped[str] = mapped_column(String(24), default="by_value", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="draft", nullable=False, index=True)
    allocated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    lines: Mapped[list[LandedCostAllocationLine]] = relationship(
        back_populates="voucher",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class LandedCostAllocationLine(Base, TimestampMixin):
    """Per-product landed cost allocation result inside a LandedCostVoucher."""

    __tablename__ = "landed_cost_allocation_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("landed_cost_vouchers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    allocated_overhead_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    allocated_overhead_per_unit: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    effective_landed_unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)

    voucher: Mapped[LandedCostVoucher] = relationship(back_populates="lines")
