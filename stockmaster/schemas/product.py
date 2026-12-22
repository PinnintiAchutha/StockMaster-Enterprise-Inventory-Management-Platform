"""Product and ProductBarcode Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from stockmaster.core.constants import ProductStatus, ValuationMethod


class ProductBarcodeCreate(BaseModel):
    """Payload to attach an additional barcode to a product."""

    barcode: str = Field(min_length=4, max_length=64)
    barcode_type: str = Field(default="EAN13", max_length=24)
    is_primary: bool = False


class ProductBarcodeResponse(ProductBarcodeCreate):
    """Product barcode response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int


class ProductBase(BaseModel):
    """Shared product attributes."""

    sku: str = Field(min_length=3, max_length=50)
    barcode: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=2, max_length=200)
    description: str | None = None
    category_id: int | None = None
    brand_id: int | None = None
    tax_rate_id: int | None = None
    unit_of_measure: str = Field(default="unit", max_length=32)
    purchase_price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    selling_price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    tax_percent: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0"), le=Decimal("100"))
    min_stock: int = Field(default=10, ge=0)
    max_stock: int = Field(default=1000, ge=0)
    reorder_level: int = Field(default=20, ge=0)
    reorder_quantity: int = Field(default=50, ge=1)
    lead_time_days: int = Field(default=7, ge=0)
    weight_kg: Decimal | None = Field(default=None, ge=Decimal("0"))
    dimensions: str | None = None
    valuation_method: ValuationMethod = ValuationMethod.WEIGHTED_AVERAGE
    is_batch_tracked: bool = False
    is_serial_tracked: bool = False
    is_perishable: bool = False


class ProductCreate(ProductBase):
    """Payload to create a new product."""

    status: ProductStatus = ProductStatus.ACTIVE


class ProductUpdate(BaseModel):
    """Payload to update product fields."""

    barcode: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = None
    category_id: int | None = None
    brand_id: int | None = None
    tax_rate_id: int | None = None
    unit_of_measure: str | None = None
    purchase_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    selling_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    tax_percent: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    min_stock: int | None = Field(default=None, ge=0)
    max_stock: int | None = Field(default=None, ge=0)
    reorder_level: int | None = Field(default=None, ge=0)
    reorder_quantity: int | None = Field(default=None, ge=1)
    lead_time_days: int | None = Field(default=None, ge=0)
    weight_kg: Decimal | None = Field(default=None, ge=Decimal("0"))
    dimensions: str | None = None
    image_path: str | None = None
    status: ProductStatus | None = None
    is_active: bool | None = None


class ProductResponse(ProductBase):
    """Product API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    image_path: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    barcodes: list[ProductBarcodeResponse] = Field(default_factory=list)


class ProductImportSummary(BaseModel):
    """Summary returned after bulk CSV/Excel product import."""

    total_rows: int
    created_count: int
    updated_count: int
    failed_count: int
    errors: list[str] = Field(default_factory=list)
