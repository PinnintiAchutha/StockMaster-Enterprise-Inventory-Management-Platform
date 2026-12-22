"""Kitting / Bill of Materials (BOM) & Warehouse Dock Scheduling ORM models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.db.base import Base
from stockmaster.db.mixins import ActiveStatusMixin, AuditUserMixin, TimestampMixin


class KitDefinition(Base, TimestampMixin, ActiveStatusMixin):
    """Bill of Materials (BOM) for assembling a finished bundle SKU from component SKUs."""

    __tablename__ = "kit_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kit_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    finished_product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    components: Mapped[list[KitComponent]] = relationship(
        back_populates="kit",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class KitComponent(Base, TimestampMixin):
    """Component SKU and quantity required per 1 unit of a KitDefinition."""

    __tablename__ = "kit_components"
    __table_args__ = (UniqueConstraint("kit_id", "component_product_id", name="uq_kit_component"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("kit_definitions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component_product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_required: Mapped[int] = mapped_column(Integer, nullable=False)

    kit: Mapped[KitDefinition] = relationship(back_populates="components")


class DockAppointment(Base, TimestampMixin, AuditUserMixin):
    """Scheduled warehouse dock appointment for inbound POs or outbound shipments."""

    __tablename__ = "dock_appointments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    appointment_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dock_door: Mapped[str] = mapped_column(String(32), nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(24), nullable=False)
    carrier: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
