"""Dashboard Customization, Saved Filter Views, Consignment Stock, and Drop-Ship ORM models."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from stockmaster.db.base import Base
from stockmaster.db.mixins import AuditUserMixin, TimestampMixin


class DashboardWidgetConfig(Base, TimestampMixin):
    """Per-user customizable dashboard widget layout and visibility."""

    __tablename__ = "dashboard_widget_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    widget_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    position_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[str | None] = mapped_column(Text, nullable=True)


class SavedFilterView(Base, TimestampMixin):
    """Saved search/filter preset for inventory, orders, or reports."""

    __tablename__ = "saved_filter_views"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    filters_json: Mapped[str] = mapped_column(Text, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ConsignmentStock(Base, TimestampMixin, AuditUserMixin):
    """Supplier-owned consignment inventory held in a StockMaster warehouse."""

    __tablename__ = "consignment_stock"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    consignment_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_consumed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    agreed_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)

    @property
    def quantity_remaining(self) -> int:
        """Return unconsumed consignment quantity."""
        return max(0, self.quantity_received - self.quantity_consumed)


class DropShipOrder(Base, TimestampMixin, AuditUserMixin):
    """Direct supplier-to-customer drop-ship fulfillment order."""

    __tablename__ = "drop_ship_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dropship_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    sales_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("sales_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    supplier_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ordered", nullable=False, index=True)
    tracking_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    expected_ship_date: Mapped[date | None] = mapped_column(Date, nullable=True)
