"""Sales Territory, Commission Ledger, and Local Alert Rule ORM models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class SalesTerritory(Base, TimestampMixin, AuditUserMixin):
    """Geographic or market-segment sales territory."""

    __tablename__ = "sales_territories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    country: Mapped[str] = mapped_column(String(80), default="US", nullable=False)
    manager_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    target_revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SalesCommissionRule(Base, TimestampMixin, AuditUserMixin):
    """Tiered sales commission rule optionally scoped to a territory."""

    __tablename__ = "sales_commission_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    territory_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("sales_territories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tier_min_revenue: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    commission_rate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    bonus_flat_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SalesCommissionLedger(Base, TimestampMixin, AuditUserMixin):
    """Accrued sales commission entry tied to a sales order."""

    __tablename__ = "sales_commission_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sales_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sales_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    territory_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("sales_territories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    rep_username: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    order_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    commission_rate_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="accrued", nullable=False, index=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AlertRuleDefinition(Base, TimestampMixin, AuditUserMixin):
    """Local threshold-based operational alert rule (100% offline)."""

    __tablename__ = "alert_rule_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    operator: Mapped[str] = mapped_column(String(8), nullable=False)
    threshold_value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="warning", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
