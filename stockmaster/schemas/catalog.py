"""Catalog Pydantic schemas: Category, Brand, TaxRate, and DiscountRule."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    """Shared category fields."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    parent_id: int | None = None


class CategoryCreate(CategoryBase):
    """Payload to create a category."""


class CategoryUpdate(BaseModel):
    """Payload to update a category."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    parent_id: int | None = None
    is_active: bool | None = None


class CategoryResponse(CategoryBase):
    """Category API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class BrandBase(BaseModel):
    """Shared brand fields."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    country: str | None = None
    website: str | None = None
    description: str | None = None


class BrandCreate(BrandBase):
    """Payload to create a brand."""


class BrandUpdate(BaseModel):
    """Payload to update a brand."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    country: str | None = None
    website: str | None = None
    description: str | None = None
    is_active: bool | None = None


class BrandResponse(BrandBase):
    """Brand API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class TaxRateCreate(BaseModel):
    """Payload to create a tax rate."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=100)
    rate_percent: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    is_compound: bool = False
    description: str | None = None


class TaxRateResponse(TaxRateCreate):
    """Tax rate API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class DiscountRuleCreate(BaseModel):
    """Payload to create a discount rule."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    discount_type: str = Field(default="percentage", pattern="^(percentage|fixed)$")
    value: Decimal = Field(gt=Decimal("0"))
    min_order_amount: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    min_quantity: int = Field(default=1, ge=1)
    start_date: date | None = None
    end_date: date | None = None
    category_id: int | None = None


class DiscountRuleResponse(DiscountRuleCreate):
    """Discount rule API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime
