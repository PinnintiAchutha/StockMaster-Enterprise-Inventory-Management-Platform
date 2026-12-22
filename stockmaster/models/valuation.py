"""Advanced Valuation Layers, Snapshots, Batch Quarantine, and Serial Lifecycle ORM models."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class InventoryCostLayer(Base, TimestampMixin):
    """FIFO/LIFO inventory cost layer with landed cost breakdown."""

    __tablename__ = "inventory_cost_layers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    layer_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    original_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    base_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    landed_cost_per_unit: Mapped[Decimal] = mapped_column(
        Numeric(12, 4), default=Decimal("0.0000"), nullable=False
    )
    reference_number: Mapped[str | None] = mapped_column(String(64), nullable=True)

    @property
    def effective_unit_cost(self) -> Decimal:
        """Return total unit cost including landed freight/duty allocation."""
        return self.base_unit_cost + self.landed_cost_per_unit


class ValuationSnapshot(Base, TimestampMixin):
    """Point-in-time inventory valuation snapshot across FIFO, LIFO, and WAC."""

    __tablename__ = "valuation_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True, index=True
    )
    total_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    fifo_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    lifo_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    wac_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gmroi: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0000"), nullable=False)


class BatchQuarantine(Base, TimestampMixin, AuditUserMixin):
    """Quarantine hold record for expired, damaged, or recalled batches."""

    __tablename__ = "batch_quarantines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quarantine_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    batch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("product_batches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quarantined_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="quarantined", nullable=False, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class SerialLifecycleEvent(Base, TimestampMixin):
    """Immutable lifecycle event for a serialized inventory unit."""

    __tablename__ = "serial_lifecycle_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    serial_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("serial_numbers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    warehouse_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True
    )
    reference_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
