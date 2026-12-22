"""Unit tests for PurchaseService, SalesService, and InvoiceService."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from stockmaster.core.constants import (
    InvoiceStatus,
    PurchaseOrderStatus,
    ReturnType,
    SalesOrderStatus,
)
from stockmaster.core.exceptions import InsufficientStockError
from stockmaster.models import Customer, Product, Supplier, Warehouse
from stockmaster.schemas.purchase import (
    GoodsReceiptCreate,
    PurchaseItemCreate,
    PurchaseOrderCreate,
    ReceiveItemInput,
    SupplierPaymentCreate,
)
from stockmaster.schemas.sales import (
    CustomerPaymentCreate,
    DispatchItemInput,
    GoodsDispatchCreate,
    SalesItemCreate,
    SalesOrderCreate,
    StockReturnCreate,
)
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.invoice_service import InvoiceService
from stockmaster.services.purchase_service import PurchaseService
from stockmaster.services.sales_service import SalesService
from stockmaster.utils.pdf_invoice import render_invoice_pdf


def test_full_purchase_sales_invoice_and_return_lifecycle(db_session: Session) -> None:
    """Verify end-to-end PO receiving, SO reservation/dispatch, invoicing, payments, and returns."""
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    sup = Supplier(code="SUP-T1", name="Test Supplier")
    cust = Customer(code="CUST-T1", name="Test Customer")
    prod = Product(
        sku="SKU-ORD-001",
        name="Order Lifecycle Product",
        purchase_price=Decimal("50.00"),
        selling_price=Decimal("100.00"),
        tax_percent=Decimal("10.000"),
    )
    db_session.add_all([sup, cust, prod])
    db_session.commit()

    po_svc = PurchaseService(db_session)
    so_svc = SalesService(db_session)
    inv_svc = InventoryService(db_session)
    invoice_svc = InvoiceService(db_session)

    # 1. Create and approve PO
    po = po_svc.create_purchase_order(
        PurchaseOrderCreate(
            supplier_id=sup.id,
            warehouse_id=wh.id,
            items=[
                PurchaseItemCreate(
                    product_id=prod.id,
                    quantity_ordered=20,
                    unit_cost=Decimal("50.00"),
                    tax_percent=Decimal("10.000"),
                )
            ],
        )
    )
    assert po.total_amount == Decimal("1100.00")
    po = po_svc.approve_purchase_order(po.id)
    assert po.status == PurchaseOrderStatus.APPROVED.value

    # 2. Partial receive (10 units) then remaining (10 units)
    po_svc.receive_goods(
        po.id,
        GoodsReceiptCreate(items=[ReceiveItemInput(purchase_item_id=po.items[0].id, quantity_received=10)]),
    )
    db_session.refresh(po)
    assert po.status == PurchaseOrderStatus.PARTIALLY_RECEIVED.value

    po_svc.receive_goods(
        po.id,
        GoodsReceiptCreate(items=[ReceiveItemInput(purchase_item_id=po.items[0].id, quantity_received=10)]),
    )
    db_session.refresh(po)
    assert po.status == PurchaseOrderStatus.RECEIVED.value
    assert inv_svc.inv_repo.get_total_on_hand(prod.id) == 20

    # 3. Purchase invoice & supplier payment
    p_inv = invoice_svc.generate_purchase_invoice(po.id)
    po_svc.record_supplier_payment(
        SupplierPaymentCreate(
            supplier_id=sup.id,
            purchase_order_id=po.id,
            invoice_id=p_inv.id,
            amount=Decimal("1100.00"),
        )
    )
    db_session.refresh(p_inv)
    assert p_inv.status == InvoiceStatus.PAID.value

    # 4. Sales order exceeding available stock must fail
    with pytest.raises(InsufficientStockError):
        so_svc.create_sales_order(
            SalesOrderCreate(
                customer_id=cust.id,
                warehouse_id=wh.id,
                items=[SalesItemCreate(product_id=prod.id, quantity_ordered=25)],
            )
        )

    # 5. Valid sales order reserves stock, dispatch deducts stock
    so = so_svc.create_sales_order(
        SalesOrderCreate(
            customer_id=cust.id,
            warehouse_id=wh.id,
            items=[SalesItemCreate(product_id=prod.id, quantity_ordered=8)],
        )
    )
    inv_rec = inv_svc.inv_repo.get_by_product_warehouse(prod.id, wh.id)
    assert inv_rec is not None and inv_rec.quantity_reserved == 8
    assert inv_rec.quantity_available == 12

    so_svc.dispatch_goods(
        so.id,
        GoodsDispatchCreate(
            items=[DispatchItemInput(sales_item_id=so.items[0].id, quantity_dispatched=8)],
            carrier="UPS",
        ),
    )
    db_session.refresh(so)
    assert so.status == SalesOrderStatus.DISPATCHED.value
    assert inv_svc.inv_repo.get_total_on_hand(prod.id) == 12

    # 6. Sales invoice PDF & customer payment
    s_inv = invoice_svc.generate_sales_invoice(so.id)
    pdf_bytes = render_invoice_pdf(s_inv)
    assert pdf_bytes.startswith(b"%PDF")

    so_svc.record_customer_payment(
        CustomerPaymentCreate(
            customer_id=cust.id,
            sales_order_id=so.id,
            invoice_id=s_inv.id,
            amount=so.total_amount,
        )
    )
    db_session.refresh(so)
    assert so.status == SalesOrderStatus.COMPLETED.value

    # 7. Customer return restocks inventory
    so_svc.process_return(
        StockReturnCreate(
            return_type=ReturnType.CUSTOMER_RETURN,
            product_id=prod.id,
            warehouse_id=wh.id,
            sales_order_id=so.id,
            quantity=2,
            refund_amount=Decimal("200.00"),
            restockable=True,
            reason="Customer ordered wrong size",
        )
    )
    assert inv_svc.inv_repo.get_total_on_hand(prod.id) == 14
