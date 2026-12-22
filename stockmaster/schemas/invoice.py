"""Invoice and InvoiceLine Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class InvoiceLineResponse(BaseModel):
    """Invoice line item response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int | None = None
    description: str
    quantity: int
    unit_price: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    line_total: Decimal


class InvoiceResponse(BaseModel):
    """Invoice API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    invoice_type: str
    status: str
    purchase_order_id: int | None = None
    sales_order_id: int | None = None
    supplier_id: int | None = None
    customer_id: int | None = None
    issue_date: date
    due_date: date | None = None
    subtotal: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    notes: str | None = None
    lines: list[InvoiceLineResponse] = Field(default_factory=list)
    created_at: datetime
