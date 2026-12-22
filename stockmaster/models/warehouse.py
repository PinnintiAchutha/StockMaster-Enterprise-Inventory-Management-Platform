"""Warehouse, Zone, and Bin ORM models."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.db.base import Base
from stockmaster.db.mixins import ActiveStatusMixin, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from stockmaster.models.branch import Branch
    from stockmaster.models.user import User


class Warehouse(Base, TimestampMixin, ActiveStatusMixin, SoftDeleteMixin):
    """Physical warehouse facility belonging to a branch."""

    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    branch_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("branches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    manager_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    total_capacity_units: Mapped[int] = mapped_column(Integer, default=100000, nullable=False)
    total_area_sqft: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    branch: Mapped[Branch | None] = relationship(back_populates="warehouses", lazy="selectin")
    manager: Mapped[User | None] = relationship(lazy="selectin")
    zones: Mapped[list[WarehouseZone]] = relationship(
        back_populates="warehouse",
        cascade="all, delete-orphan",
    )


class WarehouseZone(Base, TimestampMixin, ActiveStatusMixin):
    """Logical storage zone within a warehouse (e.g., Cold Storage, Bulk, Picking)."""

    __tablename__ = "warehouse_zones"
    __table_args__ = (UniqueConstraint("warehouse_id", "code", name="uq_warehouse_zone_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(40), default="standard", nullable=False)
    capacity_units: Mapped[int] = mapped_column(Integer, default=10000, nullable=False)

    warehouse: Mapped[Warehouse] = relationship(back_populates="zones")
    bins: Mapped[list[WarehouseBin]] = relationship(
        back_populates="zone",
        cascade="all, delete-orphan",
    )


class WarehouseBin(Base, TimestampMixin, ActiveStatusMixin):
    """Specific rack/shelf/bin location inside a warehouse zone."""

    __tablename__ = "warehouse_bins"
    __table_args__ = (UniqueConstraint("zone_id", "code", name="uq_zone_bin_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    zone_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouse_zones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    aisle: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rack: Mapped[str | None] = mapped_column(String(20), nullable=True)
    shelf: Mapped[str | None] = mapped_column(String(20), nullable=True)
    capacity_units: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)

    zone: Mapped[WarehouseZone] = relationship(back_populates="bins")
