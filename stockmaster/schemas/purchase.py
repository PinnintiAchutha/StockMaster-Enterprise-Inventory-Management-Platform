"""Purchase order, goods receipt, and supplier payment Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from stockmaster.core.constants import PaymentMethod


class PurchaseItemCreate(BaseModel):
    """Line item when creating a purchase order."""

    product_id: int
    quantity_ordered: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=Decimal("0"))
    tax_percent: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0"), le=Decimal("100"))
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class PurchaseItemResponse(PurchaseItemCreate):
    """Purchase order line item response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_order_id: int
    quantity_received: int
    line_total: Decimal


class PurchaseOrderCreate(BaseModel):
    """Payload to create a purchase order."""

    supplier_id: int
    warehouse_id: int
    order_date: date | None = None
    expected_delivery_date: date | None = None
    shipping_cost: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    notes: str | None = None
    items: list[PurchaseItemCreate] = Field(min_length=1)


class PurchaseOrderResponse(BaseModel):
    """Purchase order API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    po_number: str
    supplier_id: int
    warehouse_id: int
    status: str
    order_date: date
    expected_delivery_date: date | None = None
    received_date: date | None = None
    subtotal: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    notes: str | None = None
    items: list[PurchaseItemResponse] = Field(default_factory=list)
    created_at: datetime


class ReceiveItemInput(BaseModel):
    """Quantity received for a specific purchase item."""

    purchase_item_id: int
    quantity_received: int = Field(gt=0)
    batch_number: str | None = None
    expiry_date: date | None = None


class GoodsReceiptCreate(BaseModel):
    """Payload to receive goods against a purchase order."""

    items: list[ReceiveItemInput] = Field(min_length=1)
    notes: str | None = None


class GoodsReceiptResponse(BaseModel):
    """Goods receipt confirmation response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_number: str
    purchase_order_id: int
    warehouse_id: int
    received_at: datetime
    notes: str | None = None


class SupplierPaymentCreate(BaseModel):
    """Payload to record a payment to a supplier."""

    supplier_id: int
    purchase_order_id: int | None = None
    invoice_id: int | None = None
    amount: Decimal = Field(gt=Decimal("0"))
    payment_method: PaymentMethod = PaymentMethod.BANK_TRANSFER
    payment_date: date | None = None
    reference_number: str | None = None
    notes: str | None = None


class SupplierPaymentResponse(BaseModel):
    """Supplier payment API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_number: str
    supplier_id: int
    purchase_order_id: int | None = None
    invoice_id: int | None = None
    amount: Decimal
    payment_method: str
    payment_date: date
    reference_number: str | None = None
    notes: str | None = None
    created_at: datetime
