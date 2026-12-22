"""Supplier and Customer Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SupplierBase(BaseModel):
    """Shared supplier attributes."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=180)
    contact_person: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms_days: int = Field(default=30, ge=0, le=365)
    credit_limit: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    rating: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0"), le=Decimal("5"))
    notes: str | None = None


class SupplierCreate(SupplierBase):
    """Payload to create a supplier."""


class SupplierUpdate(BaseModel):
    """Payload to update a supplier."""

    name: str | None = Field(default=None, min_length=2, max_length=180)
    contact_person: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms_days: int | None = Field(default=None, ge=0, le=365)
    credit_limit: Decimal | None = Field(default=None, ge=Decimal("0"))
    rating: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("5"))
    notes: str | None = None
    is_active: bool | None = None


class SupplierResponse(SupplierBase):
    """Supplier API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    outstanding_balance: Decimal
    is_active: bool
    created_at: datetime


class CustomerBase(BaseModel):
    """Shared customer attributes."""

    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=180)
    customer_type: str = Field(default="business", pattern="^(business|individual|wholesale)$")
    contact_person: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    billing_address: str | None = None
    shipping_address: str | None = None
    city: str | None = None
    country: str | None = None
    tax_id: str | None = None
    credit_limit: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    notes: str | None = None


class CustomerCreate(CustomerBase):
    """Payload to create a customer."""


class CustomerUpdate(BaseModel):
    """Payload to update a customer."""

    name: str | None = Field(default=None, min_length=2, max_length=180)
    customer_type: str | None = Field(default=None, pattern="^(business|individual|wholesale)$")
    contact_person: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    billing_address: str | None = None
    shipping_address: str | None = None
    city: str | None = None
    country: str | None = None
    tax_id: str | None = None
    credit_limit: Decimal | None = Field(default=None, ge=Decimal("0"))
    notes: str | None = None
    is_active: bool | None = None


class CustomerResponse(CustomerBase):
    """Customer API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    outstanding_balance: Decimal
    loyalty_points: int
    is_active: bool
    created_at: datetime
