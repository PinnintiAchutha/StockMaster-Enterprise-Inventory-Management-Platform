"""Vendor Contracts, Customer Ledger/Loyalty, and B2B Price List Services."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import PurchaseOrderStatus
from stockmaster.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from stockmaster.core.validators import validate_code
from stockmaster.models import CustomerPayment, Invoice, PurchaseOrder, SalesOrder, User
from stockmaster.models.commerce_ext import PriceList, PriceListItem, VendorContract
from stockmaster.repositories.partner_repo import CustomerRepository, SupplierRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.schemas.commerce_ext import (
    PriceListCreate,
    PriceListItemCreate,
    VendorContractCreate,
)


class VendorContractService:
    """Manages supplier contracts, renewal alerts, and commitment tracking."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.supplier_repo = SupplierRepository(db)

    def _gen_number(self) -> str:
        return f"CTR-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def create_contract(
        self,
        payload: VendorContractCreate,
        *,
        actor: User | None = None,
    ) -> VendorContract:
        """Create a new supplier contract."""
        self.supplier_repo.get_or_404(payload.supplier_id)
        if payload.end_date <= payload.start_date:
            raise BusinessRuleError("Contract end_date must be after start_date.")

        ctr = VendorContract(
            contract_number=self._gen_number(),
            supplier_id=payload.supplier_id,
            title=payload.title.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            sla_lead_time_days=payload.sla_lead_time_days,
            min_annual_commitment=payload.min_annual_commitment,
            discount_rebate_pct=payload.discount_rebate_pct,
            terms_notes=payload.terms_notes,
            created_by=actor.id if actor else None,
        )
        self.db.add(ctr)
        self.db.commit()
        self.db.refresh(ctr)
        return ctr

    def evaluate_commitment(self, contract_id: int) -> dict[str, Any]:
        """Compare actual PO spend during the contract window against min_annual_commitment."""
        ctr = self.db.execute(
            select(VendorContract).where(VendorContract.id == contract_id)
        ).scalar_one_or_none()
        if ctr is None:
            raise NotFoundError(f"Contract #{contract_id} not found.")

        pos = list(
            self.db.execute(
                select(PurchaseOrder).where(
                    PurchaseOrder.supplier_id == ctr.supplier_id,
                    PurchaseOrder.order_date >= ctr.start_date,
                    PurchaseOrder.order_date <= ctr.end_date,
                    PurchaseOrder.status != PurchaseOrderStatus.CANCELLED.value,
                )
            )
            .scalars()
            .all()
        )
        actual_spend = sum((p.total_amount for p in pos), Decimal("0.00"))
        commitment = ctr.min_annual_commitment
        attainment_pct = (
            round((float(actual_spend) / float(commitment)) * 100.0, 2)
            if commitment > 0
            else 100.0
        )
        return {
            "contract_number": ctr.contract_number,
            "supplier_id": ctr.supplier_id,
            "min_commitment": float(commitment),
            "actual_spend": float(round(actual_spend, 2)),
            "attainment_percent": attainment_pct,
            "days_until_expiry": (ctr.end_date - date.today()).days,
        }


class CustomerLedgerService:
    """Computes customer transaction history, net balance, and loyalty rewards."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.customer_repo = CustomerRepository(db)

    def get_customer_ledger(self, customer_id: int) -> dict[str, Any]:
        """Return chronological orders, invoices, and payments for a customer."""
        cust = self.customer_repo.get_or_404(customer_id)
        orders = list(
            self.db.execute(select(SalesOrder).where(SalesOrder.customer_id == customer_id))
            .scalars()
            .all()
        )
        payments = list(
            self.db.execute(select(CustomerPayment).where(CustomerPayment.customer_id == customer_id))
            .scalars()
            .all()
        )
        invoices = list(
            self.db.execute(select(Invoice).where(Invoice.customer_id == customer_id))
            .scalars()
            .all()
        )
        total_ordered = sum((o.total_amount for o in orders), Decimal("0.00"))
        total_paid = sum((p.amount for p in payments), Decimal("0.00"))

        return {
            "customer_id": cust.id,
            "customer_code": cust.code,
            "customer_name": cust.name,
            "loyalty_points": cust.loyalty_points,
            "credit_limit": float(cust.credit_limit),
            "outstanding_balance": float(cust.outstanding_balance),
            "total_orders": len(orders),
            "total_invoices": len(invoices),
            "total_ordered_amount": float(round(total_ordered, 2)),
            "total_paid_amount": float(round(total_paid, 2)),
            "orders": [
                {"so_number": o.so_number, "date": o.order_date.isoformat(), "total": float(o.total_amount), "status": o.status}
                for o in orders
            ],
            "payments": [
                {"payment_number": p.payment_number, "date": p.payment_date.isoformat(), "amount": float(p.amount), "method": p.payment_method}
                for p in payments
            ],
        }

    def award_loyalty_points(self, customer_id: int, purchase_amount: Decimal) -> int:
        """Award 1 loyalty point per $10 spent and return new total."""
        cust = self.customer_repo.get_or_404(customer_id)
        points = int(purchase_amount // Decimal("10"))
        cust.loyalty_points += max(0, points)
        self.db.commit()
        return cust.loyalty_points


class PriceListService:
    """Manages B2B/wholesale price lists and product price overrides."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)

    def create_price_list(self, payload: PriceListCreate) -> PriceList:
        """Create a new customer-segment price list."""
        code = validate_code(payload.code, "Price List Code")
        if self.db.execute(select(PriceList).where(PriceList.code == code)).scalar_one_or_none():
            raise ConflictError(f"Price list '{code}' already exists.")
        pl = PriceList(
            code=code,
            name=payload.name.strip(),
            customer_type=payload.customer_type,
            currency=payload.currency.upper(),
            is_default=payload.is_default,
        )
        self.db.add(pl)
        self.db.commit()
        self.db.refresh(pl)
        return pl

    def set_item_price(self, price_list_id: int, payload: PriceListItemCreate) -> PriceListItem:
        """Create or update a product price override inside a price list."""
        pl = self.db.execute(select(PriceList).where(PriceList.id == price_list_id)).scalar_one_or_none()
        if pl is None:
            raise NotFoundError(f"Price list #{price_list_id} not found.")
        self.product_repo.get_or_404(payload.product_id)

        item = self.db.execute(
            select(PriceListItem).where(
                PriceListItem.price_list_id == price_list_id,
                PriceListItem.product_id == payload.product_id,
            )
        ).scalar_one_or_none()
        if item is None:
            item = PriceListItem(
                price_list_id=price_list_id,
                product_id=payload.product_id,
                unit_price=payload.unit_price,
                min_qty=payload.min_qty,
            )
            self.db.add(item)
        else:
            item.unit_price = payload.unit_price
            item.min_qty = payload.min_qty

        self.db.commit()
        self.db.refresh(item)
        return item

    def resolve_price(self, price_list_id: int, product_id: int, quantity: int = 1) -> Decimal:
        """Resolve unit price from price list if min_qty is met, else fall back to product price."""
        product = self.product_repo.get_or_404(product_id)
        item = self.db.execute(
            select(PriceListItem).where(
                PriceListItem.price_list_id == price_list_id,
                PriceListItem.product_id == product_id,
            )
        ).scalar_one_or_none()
        if item is not None and quantity >= item.min_qty:
            return item.unit_price
        return product.selling_price
