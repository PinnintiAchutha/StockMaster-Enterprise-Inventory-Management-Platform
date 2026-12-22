"""Sales order, goods dispatch, customer payment, and stock return schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from stockmaster.core.constants import PaymentMethod, ReturnType


class SalesItemCreate(BaseModel):
    """Line item when creating a sales order."""

    product_id: int
    quantity_ordered: int = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    tax_percent: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))


class SalesItemResponse(BaseModel):
    """Sales order line item response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sales_order_id: int
    product_id: int
    quantity_ordered: int
    quantity_dispatched: int
    unit_price: Decimal
    cost_price_at_sale: Decimal
    tax_percent: Decimal
    discount_amount: Decimal
    line_total: Decimal


class SalesOrderCreate(BaseModel):
    """Payload to create a sales order."""

    customer_id: int
    warehouse_id: int
    order_date: date | None = None
    due_date: date | None = None
    shipping_cost: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    notes: str | None = None
    items: list[SalesItemCreate] = Field(min_length=1)


class SalesOrderResponse(BaseModel):
    """Sales order API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    so_number: str
    customer_id: int
    warehouse_id: int
    status: str
    order_date: date
    due_date: date | None = None
    dispatched_date: date | None = None
    subtotal: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    notes: str | None = None
    items: list[SalesItemResponse] = Field(default_factory=list)
    created_at: datetime


class DispatchItemInput(BaseModel):
    """Quantity dispatched for a specific sales item."""

    sales_item_id: int
    quantity_dispatched: int = Field(gt=0)


class GoodsDispatchCreate(BaseModel):
    """Payload to dispatch goods for a sales order."""

    items: list[DispatchItemInput] = Field(min_length=1)
    carrier: str | None = None
    tracking_number: str | None = None
    notes: str | None = None


class GoodsDispatchResponse(BaseModel):
    """Goods dispatch response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    dispatch_number: str
    sales_order_id: int
    warehouse_id: int
    dispatched_at: datetime
    carrier: str | None = None
    tracking_number: str | None = None
    notes: str | None = None


class CustomerPaymentCreate(BaseModel):
    """Payload to record a payment from a customer."""

    customer_id: int
    sales_order_id: int | None = None
    invoice_id: int | None = None
    amount: Decimal = Field(gt=Decimal("0"))
    payment_method: PaymentMethod = PaymentMethod.BANK_TRANSFER
    payment_date: date | None = None
    reference_number: str | None = None
    notes: str | None = None


class CustomerPaymentResponse(BaseModel):
    """Customer payment API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_number: str
    customer_id: int
    sales_order_id: int | None = None
    invoice_id: int | None = None
    amount: Decimal
    payment_method: str
    payment_date: date
    reference_number: str | None = None
    notes: str | None = None
    created_at: datetime


class StockReturnCreate(BaseModel):
    """Payload to create a customer or supplier stock return."""

    return_type: ReturnType
    product_id: int
    warehouse_id: int
    sales_order_id: int | None = None
    purchase_order_id: int | None = None
    quantity: int = Field(gt=0)
    refund_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    restockable: bool = True
    reason: str = Field(min_length=3, max_length=500)


class StockReturnResponse(BaseModel):
    """Stock return API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    return_number: str
    return_type: str
    status: str
    product_id: int
    warehouse_id: int
    sales_order_id: int | None = None
    purchase_order_id: int | None = None
    quantity: int
    refund_amount: Decimal
    restockable: bool
    reason: str
    created_at: datetime
