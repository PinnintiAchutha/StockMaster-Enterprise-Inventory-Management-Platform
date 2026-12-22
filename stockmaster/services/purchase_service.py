"""Purchase order, goods receiving, and supplier payment service."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import (
    AuditAction,
    InvoiceStatus,
    PurchaseOrderStatus,
    StockMovementType,
)
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.models.batch import ProductBatch
from stockmaster.models.purchase import (
    GoodsReceipt,
    PurchaseItem,
    PurchaseOrder,
    SupplierPayment,
)
from stockmaster.models.user import User
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.partner_repo import SupplierRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.purchase_repo import (
    GoodsReceiptRepository,
    PurchaseOrderRepository,
    SupplierPaymentRepository,
)
from stockmaster.repositories.sales_repo import InvoiceRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.purchase import (
    GoodsReceiptCreate,
    PurchaseOrderCreate,
    SupplierPaymentCreate,
)
from stockmaster.services.audit_service import AuditService
from stockmaster.services.inventory_service import InventoryService


class PurchaseService:
    """Handles purchase orders, goods receiving, and supplier payments."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.po_repo = PurchaseOrderRepository(db)
        self.receipt_repo = GoodsReceiptRepository(db)
        self.payment_repo = SupplierPaymentRepository(db)
        self.supplier_repo = SupplierRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.invoice_repo = InvoiceRepository(db)
        self.inventory_svc = InventoryService(db)
        self.audit = AuditService(db)

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def create_purchase_order(
        self,
        payload: PurchaseOrderCreate,
        *,
        actor: User | None = None,
    ) -> PurchaseOrder:
        """Create a purchase order and compute line totals, taxes, and incoming stock."""
        supplier = self.supplier_repo.get_or_404(payload.supplier_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)

        po = PurchaseOrder(
            po_number=self._gen_number("PO"),
            supplier_id=supplier.id,
            warehouse_id=payload.warehouse_id,
            status=PurchaseOrderStatus.SUBMITTED.value,
            order_date=payload.order_date or date.today(),
            expected_delivery_date=payload.expected_delivery_date,
            shipping_cost=payload.shipping_cost,
            discount_amount=payload.discount_amount,
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )

        subtotal = Decimal("0.00")
        tax_total = Decimal("0.00")

        for item_in in payload.items:
            product = self.product_repo.get_or_404(item_in.product_id)
            line_sub = Decimal(item_in.quantity_ordered) * item_in.unit_cost
            line_tax = (line_sub - item_in.discount_amount) * (item_in.tax_percent / Decimal("100"))
            line_total = max(Decimal("0.00"), line_sub - item_in.discount_amount + line_tax)

            subtotal += line_sub
            tax_total += line_tax

            po.items.append(
                PurchaseItem(
                    product_id=product.id,
                    quantity_ordered=item_in.quantity_ordered,
                    unit_cost=item_in.unit_cost,
                    tax_percent=item_in.tax_percent,
                    discount_amount=item_in.discount_amount,
                    line_total=round(line_total, 2),
                )
            )
            inv = self.inv_repo.get_or_create(product.id, payload.warehouse_id)
            inv.quantity_incoming += item_in.quantity_ordered

        po.subtotal = round(subtotal, 2)
        po.tax_amount = round(tax_total, 2)
        po.total_amount = round(
            max(Decimal("0.00"), subtotal + tax_total + payload.shipping_cost - payload.discount_amount),
            2,
        )
        supplier.outstanding_balance += po.total_amount

        self.po_repo.create(po)
        self.audit.log_action(
            action=AuditAction.CREATE.value,
            entity_type="purchase_order",
            entity_id=po.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"po_number": po.po_number, "total_amount": str(po.total_amount)},
        )
        self.db.commit()
        return po

    def approve_purchase_order(self, po_id: int, *, actor: User | None = None) -> PurchaseOrder:
        """Approve a submitted purchase order."""
        po = self.po_repo.get_or_404(po_id)
        if po.status not in {PurchaseOrderStatus.DRAFT.value, PurchaseOrderStatus.SUBMITTED.value}:
            raise BusinessRuleError(f"Purchase order '{po.po_number}' cannot be approved in status '{po.status}'.")
        po.status = PurchaseOrderStatus.APPROVED.value
        po.approved_by = actor.id if actor else None
        po.approved_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(po)
        return po

    def receive_goods(
        self,
        po_id: int,
        payload: GoodsReceiptCreate,
        *,
        actor: User | None = None,
    ) -> GoodsReceipt:
        """Receive purchased goods into warehouse inventory atomically."""
        po = self.po_repo.get_or_404(po_id)
        if po.status in {PurchaseOrderStatus.CANCELLED.value, PurchaseOrderStatus.RECEIVED.value}:
            raise BusinessRuleError(f"Cannot receive goods for PO '{po.po_number}' in status '{po.status}'.")

        item_map = {item.id: item for item in po.items}
        receipt = GoodsReceipt(
            receipt_number=self._gen_number("GRN"),
            purchase_order_id=po.id,
            warehouse_id=po.warehouse_id,
            received_by=actor.id if actor else None,
            created_by=actor.id if actor else None,
            notes=payload.notes,
        )
        self.receipt_repo.create(receipt)

        for rec_in in payload.items:
            po_item = item_map.get(rec_in.purchase_item_id)
            if po_item is None:
                raise BusinessRuleError(f"Purchase item #{rec_in.purchase_item_id} does not belong to PO '{po.po_number}'.")

            remaining = po_item.quantity_ordered - po_item.quantity_received
            if rec_in.quantity_received > remaining:
                raise BusinessRuleError(
                    f"Cannot receive {rec_in.quantity_received} units; only {remaining} remaining on item #{po_item.id}."
                )

            batch_id: int | None = None
            if rec_in.batch_number or rec_in.expiry_date:
                batch_num = rec_in.batch_number or self._gen_number("LOT")
                batch = ProductBatch(
                    product_id=po_item.product_id,
                    warehouse_id=po.warehouse_id,
                    batch_number=batch_num,
                    expiry_date=rec_in.expiry_date,
                    initial_quantity=rec_in.quantity_received,
                    remaining_quantity=rec_in.quantity_received,
                    unit_cost=po_item.unit_cost,
                )
                self.db.add(batch)
                self.db.flush()
                batch_id = batch.id

            po_item.quantity_received += rec_in.quantity_received
            inv = self.inv_repo.get_or_create(po_item.product_id, po.warehouse_id)
            inv.quantity_incoming = max(0, inv.quantity_incoming - rec_in.quantity_received)

            self.inventory_svc.apply_stock_change(
                product_id=po_item.product_id,
                warehouse_id=po.warehouse_id,
                quantity_delta=rec_in.quantity_received,
                movement_type=StockMovementType.PURCHASE_RECEIPT,
                unit_cost=po_item.unit_cost,
                batch_id=batch_id,
                reference_type="purchase_order",
                reference_id=po.id,
                reference_number=po.po_number,
                notes=payload.notes,
                actor=actor,
            )

        all_received = all(i.quantity_received >= i.quantity_ordered for i in po.items)
        po.status = (
            PurchaseOrderStatus.RECEIVED.value
            if all_received
            else PurchaseOrderStatus.PARTIALLY_RECEIVED.value
        )
        if all_received:
            po.received_date = date.today()

        self.db.commit()
        self.db.refresh(receipt)
        return receipt

    def cancel_purchase_order(self, po_id: int, *, actor: User | None = None) -> PurchaseOrder:
        """Cancel an unreceived purchase order and revert incoming stock."""
        po = self.po_repo.get_or_404(po_id)
        if po.status in {PurchaseOrderStatus.RECEIVED.value, PurchaseOrderStatus.PARTIALLY_RECEIVED.value}:
            raise BusinessRuleError("Cannot cancel a purchase order that has already received goods.")
        if po.status == PurchaseOrderStatus.CANCELLED.value:
            return po

        for item in po.items:
            inv = self.inv_repo.get_or_create(item.product_id, po.warehouse_id)
            inv.quantity_incoming = max(0, inv.quantity_incoming - (item.quantity_ordered - item.quantity_received))

        supplier = self.supplier_repo.get_or_404(po.supplier_id)
        unpaid = max(Decimal("0.00"), po.total_amount - po.amount_paid)
        supplier.outstanding_balance = max(Decimal("0.00"), supplier.outstanding_balance - unpaid)

        po.status = PurchaseOrderStatus.CANCELLED.value
        self.audit.log_action(
            action=AuditAction.UPDATE.value,
            entity_type="purchase_order",
            entity_id=po.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"status": "cancelled"},
        )
        self.db.commit()
        self.db.refresh(po)
        return po

    def record_supplier_payment(
        self,
        payload: SupplierPaymentCreate,
        *,
        actor: User | None = None,
    ) -> SupplierPayment:
        """Record a supplier payment and update PO, invoice, and supplier balance."""
        supplier = self.supplier_repo.get_or_404(payload.supplier_id)
        if payload.purchase_order_id is not None:
            po = self.po_repo.get_or_404(payload.purchase_order_id)
            po.amount_paid += payload.amount
        if payload.invoice_id is not None:
            inv = self.invoice_repo.get_or_404(payload.invoice_id)
            inv.amount_paid += payload.amount
            inv.status = (
                InvoiceStatus.PAID.value
                if inv.amount_paid >= inv.total_amount
                else InvoiceStatus.PARTIALLY_PAID.value
            )

        supplier.outstanding_balance = max(Decimal("0.00"), supplier.outstanding_balance - payload.amount)

        payment = SupplierPayment(
            payment_number=self._gen_number("SPAY"),
            supplier_id=supplier.id,
            purchase_order_id=payload.purchase_order_id,
            invoice_id=payload.invoice_id,
            amount=payload.amount,
            payment_method=payload.payment_method.value,
            payment_date=payload.payment_date or date.today(),
            reference_number=payload.reference_number,
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        created = self.payment_repo.create(payment)
        self.db.commit()
        return created
