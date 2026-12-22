"""Product Variant, Barcode Scanning, Vendor Contract, and Price List ORM models."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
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
from stockmaster.db.mixins import ActiveStatusMixin, AuditUserMixin, TimestampMixin


class ProductVariant(Base, TimestampMixin, ActiveStatusMixin):
    """SKU variant of a parent product (e.g., Size, Color, Voltage, Packaging)."""

    __tablename__ = "product_variants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    barcode: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    attributes_json: Mapped[str] = mapped_column(Text, nullable=False)
    additional_cost: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    additional_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class BarcodeScanSession(Base, TimestampMixin, AuditUserMixin):
    """Warehouse barcode scanning session for receiving, picking, or cycle counting."""

    __tablename__ = "barcode_scan_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    workflow_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)
    total_scans: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BarcodeScanEvent(Base, TimestampMixin):
    """Individual barcode scan recorded inside a BarcodeScanSession."""

    __tablename__ = "barcode_scan_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("barcode_scan_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    barcode_value: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    product_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    matched: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class VendorContract(Base, TimestampMixin, ActiveStatusMixin, AuditUserMixin):
    """Supplier procurement contract with SLA lead-time and minimum spend terms."""

    __tablename__ = "vendor_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contract_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    supplier_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    sla_lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    min_annual_commitment: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    discount_rebate_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    terms_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PriceList(Base, TimestampMixin, ActiveStatusMixin):
    """Customer-segment or channel-specific price list."""

    __tablename__ = "price_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_type: Mapped[str] = mapped_column(String(32), default="wholesale", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PriceListItem(Base, TimestampMixin):
    """Override unit price for a product within a PriceList."""

    __tablename__ = "price_list_items"
    __table_args__ = (UniqueConstraint("price_list_id", "product_id", name="uq_pricelist_prod"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    price_list_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("price_lists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    min_qty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
