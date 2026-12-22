"""Sales order, goods dispatch, customer payment, and stock return service."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import (
    AuditAction,
    InvoiceStatus,
    ReturnStatus,
    ReturnType,
    SalesOrderStatus,
    StockMovementType,
)
from stockmaster.core.exceptions import BusinessRuleError, InsufficientStockError
from stockmaster.models.sales import (
    CustomerPayment,
    GoodsDispatch,
    SalesItem,
    SalesOrder,
    StockReturn,
)
from stockmaster.models.user import User
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.partner_repo import CustomerRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.sales_repo import (
    CustomerPaymentRepository,
    GoodsDispatchRepository,
    InvoiceRepository,
    SalesOrderRepository,
    StockReturnRepository,
)
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.sales import (
    CustomerPaymentCreate,
    GoodsDispatchCreate,
    SalesOrderCreate,
    StockReturnCreate,
)
from stockmaster.services.audit_service import AuditService
from stockmaster.services.inventory_service import InventoryService


class SalesService:
    """Handles sales orders, stock reservation, dispatch, customer payments, and returns."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.so_repo = SalesOrderRepository(db)
        self.dispatch_repo = GoodsDispatchRepository(db)
        self.payment_repo = CustomerPaymentRepository(db)
        self.return_repo = StockReturnRepository(db)
        self.customer_repo = CustomerRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.invoice_repo = InvoiceRepository(db)
        self.inventory_svc = InventoryService(db)
        self.audit = AuditService(db)

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def create_sales_order(
        self,
        payload: SalesOrderCreate,
        *,
        actor: User | None = None,
    ) -> SalesOrder:
        """Create a sales order, validate stock availability, and reserve inventory."""
        customer = self.customer_repo.get_or_404(payload.customer_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)

        so = SalesOrder(
            so_number=self._gen_number("SO"),
            customer_id=customer.id,
            warehouse_id=payload.warehouse_id,
            status=SalesOrderStatus.CONFIRMED.value,
            order_date=payload.order_date or date.today(),
            due_date=payload.due_date,
            shipping_cost=payload.shipping_cost,
            discount_amount=payload.discount_amount,
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )

        subtotal = Decimal("0.00")
        tax_total = Decimal("0.00")

        for item_in in payload.items:
            product = self.product_repo.get_or_404(item_in.product_id)
            inv = self.inv_repo.get_by_product_warehouse(product.id, payload.warehouse_id)
            available = inv.quantity_available if inv else 0
            if available < item_in.quantity_ordered:
                raise InsufficientStockError(
                    f"Insufficient available stock for '{product.sku}'. "
                    f"Available: {available}, requested: {item_in.quantity_ordered}."
                )

            unit_price = item_in.unit_price if item_in.unit_price is not None else product.selling_price
            tax_pct = item_in.tax_percent if item_in.tax_percent is not None else product.tax_percent
            line_sub = Decimal(item_in.quantity_ordered) * unit_price
            line_tax = max(Decimal("0.00"), line_sub - item_in.discount_amount) * (
                tax_pct / Decimal("100")
            )
            line_total = max(Decimal("0.00"), line_sub - item_in.discount_amount + line_tax)

            subtotal += line_sub
            tax_total += line_tax

            cost_at_sale = inv.average_cost if inv and inv.average_cost > 0 else product.purchase_price
            so.items.append(
                SalesItem(
                    product_id=product.id,
                    quantity_ordered=item_in.quantity_ordered,
                    unit_price=unit_price,
                    cost_price_at_sale=cost_at_sale,
                    tax_percent=tax_pct,
                    discount_amount=item_in.discount_amount,
                    line_total=round(line_total, 2),
                )
            )
            if inv is not None:
                inv.quantity_reserved += item_in.quantity_ordered

        so.subtotal = round(subtotal, 2)
        so.tax_amount = round(tax_total, 2)
        so.total_amount = round(
            max(Decimal("0.00"), subtotal + tax_total + payload.shipping_cost - payload.discount_amount),
            2,
        )
        customer.outstanding_balance += so.total_amount

        self.so_repo.create(so)
        self.audit.log_action(
            action=AuditAction.CREATE.value,
            entity_type="sales_order",
            entity_id=so.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"so_number": so.so_number, "total_amount": str(so.total_amount)},
        )
        self.db.commit()
        return so

    def dispatch_goods(
        self,
        so_id: int,
        payload: GoodsDispatchCreate,
        *,
        actor: User | None = None,
    ) -> GoodsDispatch:
        """Dispatch ordered goods, deduct reserved and on-hand stock atomically."""
        so = self.so_repo.get_or_404(so_id)
        if so.status in {SalesOrderStatus.CANCELLED.value, SalesOrderStatus.COMPLETED.value}:
            raise BusinessRuleError(f"Cannot dispatch goods for SO '{so.so_number}' in status '{so.status}'.")

        item_map = {item.id: item for item in so.items}
        dispatch = GoodsDispatch(
            dispatch_number=self._gen_number("DSP"),
            sales_order_id=so.id,
            warehouse_id=so.warehouse_id,
            dispatched_by=actor.id if actor else None,
            created_by=actor.id if actor else None,
            carrier=payload.carrier,
            tracking_number=payload.tracking_number,
            notes=payload.notes,
        )
        self.dispatch_repo.create(dispatch)

        for disp_in in payload.items:
            so_item = item_map.get(disp_in.sales_item_id)
            if so_item is None:
                raise BusinessRuleError(f"Sales item #{disp_in.sales_item_id} does not belong to SO '{so.so_number}'.")

            remaining = so_item.quantity_ordered - so_item.quantity_dispatched
            if disp_in.quantity_dispatched > remaining:
                raise BusinessRuleError(
                    f"Cannot dispatch {disp_in.quantity_dispatched} units; only {remaining} remaining."
                )

            inv = self.inv_repo.get_or_create(so_item.product_id, so.warehouse_id)
            inv.quantity_reserved = max(0, inv.quantity_reserved - disp_in.quantity_dispatched)
            so_item.quantity_dispatched += disp_in.quantity_dispatched

            self.inventory_svc.apply_stock_change(
                product_id=so_item.product_id,
                warehouse_id=so.warehouse_id,
                quantity_delta=-disp_in.quantity_dispatched,
                movement_type=StockMovementType.SALES_DISPATCH,
                unit_cost=so_item.cost_price_at_sale,
                reference_type="sales_order",
                reference_id=so.id,
                reference_number=so.so_number,
                notes=payload.notes,
                actor=actor,
            )

        all_dispatched = all(i.quantity_dispatched >= i.quantity_ordered for i in so.items)
        so.status = (
            SalesOrderStatus.DISPATCHED.value
            if all_dispatched
            else SalesOrderStatus.PARTIALLY_DISPATCHED.value
        )
        if all_dispatched:
            so.dispatched_date = date.today()

        self.db.commit()
        self.db.refresh(dispatch)
        return dispatch

    def cancel_sales_order(self, so_id: int, *, actor: User | None = None) -> SalesOrder:
        """Cancel an undispatched sales order and release reserved stock."""
        so = self.so_repo.get_or_404(so_id)
        if so.status in {
            SalesOrderStatus.DISPATCHED.value,
            SalesOrderStatus.PARTIALLY_DISPATCHED.value,
            SalesOrderStatus.COMPLETED.value,
        }:
            raise BusinessRuleError("Cannot cancel a sales order that has already been dispatched.")
        if so.status == SalesOrderStatus.CANCELLED.value:
            return so

        for item in so.items:
            inv = self.inv_repo.get_by_product_warehouse(item.product_id, so.warehouse_id)
            if inv is not None:
                un_dispatched = item.quantity_ordered - item.quantity_dispatched
                inv.quantity_reserved = max(0, inv.quantity_reserved - un_dispatched)

        customer = self.customer_repo.get_or_404(so.customer_id)
        unpaid = max(Decimal("0.00"), so.total_amount - so.amount_paid)
        customer.outstanding_balance = max(Decimal("0.00"), customer.outstanding_balance - unpaid)

        so.status = SalesOrderStatus.CANCELLED.value
        self.audit.log_action(
            action=AuditAction.UPDATE.value,
            entity_type="sales_order",
            entity_id=so.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"status": "cancelled"},
        )
        self.db.commit()
        self.db.refresh(so)
        return so

    def record_customer_payment(
        self,
        payload: CustomerPaymentCreate,
        *,
        actor: User | None = None,
    ) -> CustomerPayment:
        """Record a customer payment and update SO, invoice, and customer balance."""
        customer = self.customer_repo.get_or_404(payload.customer_id)
        if payload.sales_order_id is not None:
            so = self.so_repo.get_or_404(payload.sales_order_id)
            so.amount_paid += payload.amount
            if so.amount_paid >= so.total_amount and so.status == SalesOrderStatus.DISPATCHED.value:
                so.status = SalesOrderStatus.COMPLETED.value
        if payload.invoice_id is not None:
            inv = self.invoice_repo.get_or_404(payload.invoice_id)
            inv.amount_paid += payload.amount
            inv.status = (
                InvoiceStatus.PAID.value
                if inv.amount_paid >= inv.total_amount
                else InvoiceStatus.PARTIALLY_PAID.value
            )

        customer.outstanding_balance = max(Decimal("0.00"), customer.outstanding_balance - payload.amount)

        payment = CustomerPayment(
            payment_number=self._gen_number("CPAY"),
            customer_id=customer.id,
            sales_order_id=payload.sales_order_id,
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

    def process_return(self, payload: StockReturnCreate, *, actor: User | None = None) -> StockReturn:
        """Process a customer or supplier stock return and update inventory if restockable."""
        self.product_repo.get_or_404(payload.product_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)

        ret_num = self._gen_number("RET")
        ret = StockReturn(
            return_number=ret_num,
            return_type=payload.return_type.value,
            status=ReturnStatus.COMPLETED.value,
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            sales_order_id=payload.sales_order_id,
            purchase_order_id=payload.purchase_order_id,
            quantity=payload.quantity,
            refund_amount=payload.refund_amount,
            restockable=payload.restockable,
            reason=payload.reason,
            processed_by=actor.id if actor else None,
            created_by=actor.id if actor else None,
        )
        self.return_repo.create(ret)

        if payload.return_type == ReturnType.CUSTOMER_RETURN and payload.restockable:
            self.inventory_svc.apply_stock_change(
                product_id=payload.product_id,
                warehouse_id=payload.warehouse_id,
                quantity_delta=payload.quantity,
                movement_type=StockMovementType.RETURN_IN,
                reference_type="stock_return",
                reference_id=ret.id,
                reference_number=ret_num,
                notes=payload.reason,
                actor=actor,
            )
        elif payload.return_type == ReturnType.SUPPLIER_RETURN:
            self.inventory_svc.apply_stock_change(
                product_id=payload.product_id,
                warehouse_id=payload.warehouse_id,
                quantity_delta=-payload.quantity,
                movement_type=StockMovementType.RETURN_OUT,
                reference_type="stock_return",
                reference_id=ret.id,
                reference_number=ret_num,
                notes=payload.reason,
                actor=actor,
            )

        self.db.commit()
        return ret
