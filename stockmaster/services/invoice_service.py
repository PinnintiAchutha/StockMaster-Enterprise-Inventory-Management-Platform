"""Invoice generation service for Purchase Orders and Sales Orders."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import InvoiceStatus, InvoiceType
from stockmaster.models.invoice import Invoice, InvoiceLine
from stockmaster.models.user import User
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.purchase_repo import PurchaseOrderRepository
from stockmaster.repositories.sales_repo import InvoiceRepository, SalesOrderRepository


class InvoiceService:
    """Generates and manages purchase and sales invoices."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.invoice_repo = InvoiceRepository(db)
        self.po_repo = PurchaseOrderRepository(db)
        self.so_repo = SalesOrderRepository(db)
        self.product_repo = ProductRepository(db)

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def generate_purchase_invoice(self, po_id: int, *, actor: User | None = None) -> Invoice:
        """Generate a purchase invoice from an existing PurchaseOrder."""
        po = self.po_repo.get_or_404(po_id)
        status = (
            InvoiceStatus.PAID.value
            if po.amount_paid >= po.total_amount and po.total_amount > 0
            else (
                InvoiceStatus.PARTIALLY_PAID.value
                if po.amount_paid > 0
                else InvoiceStatus.ISSUED.value
            )
        )
        invoice = Invoice(
            invoice_number=self._gen_number("PINV"),
            invoice_type=InvoiceType.PURCHASE.value,
            status=status,
            purchase_order_id=po.id,
            supplier_id=po.supplier_id,
            issue_date=date.today(),
            due_date=date.today() + timedelta(days=30),
            subtotal=po.subtotal,
            tax_amount=po.tax_amount,
            discount_amount=po.discount_amount,
            total_amount=po.total_amount,
            amount_paid=po.amount_paid,
            notes=f"Generated from Purchase Order {po.po_number}",
            created_by=actor.id if actor else None,
        )
        for item in po.items:
            product = self.product_repo.get(item.product_id)
            desc = f"{product.sku} - {product.name}" if product else f"Product #{item.product_id}"
            line_sub = Decimal(item.quantity_ordered) * item.unit_cost
            line_tax = max(Decimal("0.00"), line_sub - item.discount_amount) * (
                item.tax_percent / Decimal("100")
            )
            invoice.lines.append(
                InvoiceLine(
                    product_id=item.product_id,
                    description=desc,
                    quantity=item.quantity_ordered,
                    unit_price=round(item.unit_cost, 2),
                    tax_amount=round(line_tax, 2),
                    discount_amount=item.discount_amount,
                    line_total=item.line_total,
                )
            )
        created = self.invoice_repo.create(invoice)
        self.db.commit()
        return created

    def generate_sales_invoice(self, so_id: int, *, actor: User | None = None) -> Invoice:
        """Generate a sales invoice from an existing SalesOrder."""
        so = self.so_repo.get_or_404(so_id)
        status = (
            InvoiceStatus.PAID.value
            if so.amount_paid >= so.total_amount and so.total_amount > 0
            else (
                InvoiceStatus.PARTIALLY_PAID.value
                if so.amount_paid > 0
                else InvoiceStatus.ISSUED.value
            )
        )
        invoice = Invoice(
            invoice_number=self._gen_number("SINV"),
            invoice_type=InvoiceType.SALES.value,
            status=status,
            sales_order_id=so.id,
            customer_id=so.customer_id,
            issue_date=date.today(),
            due_date=so.due_date or (date.today() + timedelta(days=30)),
            subtotal=so.subtotal,
            tax_amount=so.tax_amount,
            discount_amount=so.discount_amount,
            total_amount=so.total_amount,
            amount_paid=so.amount_paid,
            notes=f"Generated from Sales Order {so.so_number}",
            created_by=actor.id if actor else None,
        )
        for item in so.items:
            product = self.product_repo.get(item.product_id)
            desc = f"{product.sku} - {product.name}" if product else f"Product #{item.product_id}"
            line_sub = Decimal(item.quantity_ordered) * item.unit_price
            line_tax = max(Decimal("0.00"), line_sub - item.discount_amount) * (
                item.tax_percent / Decimal("100")
            )
            invoice.lines.append(
                InvoiceLine(
                    product_id=item.product_id,
                    description=desc,
                    quantity=item.quantity_ordered,
                    unit_price=item.unit_price,
                    tax_amount=round(line_tax, 2),
                    discount_amount=item.discount_amount,
                    line_total=item.line_total,
                )
            )
        created = self.invoice_repo.create(invoice)
        self.db.commit()
        return created
