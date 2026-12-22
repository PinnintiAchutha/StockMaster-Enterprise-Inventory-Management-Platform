"""Warehouse Audit Sessions and Packing Slip ORM models."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class WarehouseAuditSession(Base, TimestampMixin, AuditUserMixin):
    """Scheduled or spot physical inventory audit session for a warehouse."""

    __tablename__ = "warehouse_audit_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    audit_type: Mapped[str] = mapped_column(String(32), default="cycle_count", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="in_progress", nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    items: Mapped[list[WarehouseAuditItem]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class WarehouseAuditItem(Base, TimestampMixin):
    """Individual SKU count line inside a WarehouseAuditSession."""

    __tablename__ = "warehouse_audit_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouse_audit_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    expected_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    counted_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    variance: Mapped[int] = mapped_column(Integer, nullable=False)

    session: Mapped[WarehouseAuditSession] = relationship(back_populates="items")


class PackingSlip(Base, TimestampMixin, AuditUserMixin):
    """Outbound packing slip with carton count, weight, and carrier manifest."""

    __tablename__ = "packing_slips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slip_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    sales_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sales_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    carton_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    total_weight_kg: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal("0.00"), nullable=False
    )
    carrier: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tracking_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="packed", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
