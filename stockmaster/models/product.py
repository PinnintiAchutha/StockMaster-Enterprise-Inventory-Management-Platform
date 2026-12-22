"""Product and ProductBarcode ORM models."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from stockmaster.core.constants import ProductStatus, ValuationMethod
from stockmaster.db.base import Base
from stockmaster.db.mixins import ActiveStatusMixin, AuditUserMixin, SoftDeleteMixin, TimestampMixin

if TYPE_CHECKING:
    from stockmaster.models.catalog import Brand, Category, TaxRate


class Product(Base, TimestampMixin, ActiveStatusMixin, SoftDeleteMixin, AuditUserMixin):
    """Master product definition with pricing, thresholds, and tracking flags."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    barcode: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    brand_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("brands.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tax_rate_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("tax_rates.id", ondelete="SET NULL"), nullable=True
    )

    unit_of_measure: Mapped[str] = mapped_column(String(32), default="unit", nullable=False)
    purchase_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    selling_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    tax_percent: Mapped[Decimal] = mapped_column(
        Numeric(6, 3), default=Decimal("0.000"), nullable=False
    )

    min_stock: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_stock: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    reorder_level: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    reorder_quantity: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)

    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    dimensions: Mapped[str | None] = mapped_column(String(64), nullable=True)
    image_path: Mapped[str | None] = mapped_column(String(255), nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), default=ProductStatus.ACTIVE.value, nullable=False, index=True
    )
    valuation_method: Mapped[str] = mapped_column(
        String(24), default=ValuationMethod.WEIGHTED_AVERAGE.value, nullable=False
    )
    is_batch_tracked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_serial_tracked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_perishable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    category: Mapped[Category | None] = relationship(back_populates="products", lazy="selectin")
    brand: Mapped[Brand | None] = relationship(back_populates="products", lazy="selectin")
    tax_rate: Mapped[TaxRate | None] = relationship(lazy="selectin")
    barcodes: Mapped[list[ProductBarcode]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class ProductBarcode(Base, TimestampMixin):
    """Additional barcodes (EAN, UPC, Code128, internal) mapped to a product."""

    __tablename__ = "product_barcodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    barcode: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    barcode_type: Mapped[str] = mapped_column(String(24), default="EAN13", nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    product: Mapped[Product] = relationship(back_populates="barcodes")
