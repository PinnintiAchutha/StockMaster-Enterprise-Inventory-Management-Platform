"""RMA Returns, Inspection Grading, and Credit Memo Refund Service."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models import User
from stockmaster.models.rma_fulfillment import RMARequest
from stockmaster.repositories.partner_repo import CustomerRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.sales_repo import SalesOrderRepository
from stockmaster.schemas.rma_fulfillment import RMACreate, RMAInspectRequest
from stockmaster.services.inventory_service import InventoryService


class RMAService:
    """Manages RMA lifecycle: request -> approve -> inspect & restock -> refund/credit memo."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.so_repo = SalesOrderRepository(db)
        self.product_repo = ProductRepository(db)
        self.customer_repo = CustomerRepository(db)
        self.inv_svc = InventoryService(db)

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def get_or_404(self, rma_id: int) -> RMARequest:
        """Fetch RMA by ID or raise NotFoundError."""
        rma = self.db.execute(select(RMARequest).where(RMARequest.id == rma_id)).scalar_one_or_none()
        if rma is None:
            raise NotFoundError(f"RMA #{rma_id} not found.")
        return rma

    def create_rma(self, payload: RMACreate, *, actor: User | None = None) -> RMARequest:
        """Submit a customer return merchandise authorization request."""
        so = self.so_repo.get_or_404(payload.sales_order_id)
        self.product_repo.get_or_404(payload.product_id)

        rma = RMARequest(
            rma_number=self._gen_number("RMA"),
            sales_order_id=so.id,
            customer_id=so.customer_id,
            product_id=payload.product_id,
            warehouse_id=so.warehouse_id,
            quantity=payload.quantity,
            status="requested",
            reason=payload.reason,
            created_by=actor.id if actor else None,
        )
        self.db.add(rma)
        self.db.commit()
        self.db.refresh(rma)
        return rma

    def approve_rma(self, rma_id: int) -> RMARequest:
        """Approve a requested RMA."""
        rma = self.get_or_404(rma_id)
        if rma.status != "requested":
            raise BusinessRuleError("Only requested RMAs can be approved.")
        rma.status = "approved"
        self.db.commit()
        self.db.refresh(rma)
        return rma

    def inspect_and_refund(
        self,
        rma_id: int,
        payload: RMAInspectRequest,
        *,
        actor: User | None = None,
    ) -> RMARequest:
        """Inspect returned items, restock if grade A/B, and issue credit memo refund."""
        rma = self.get_or_404(rma_id)
        if rma.status != "approved":
            raise BusinessRuleError("RMA must be approved before inspection.")

        rma.inspection_grade = payload.inspection_grade
        rma.refund_amount = payload.refund_amount
        rma.credit_memo_number = self._gen_number("CM")
        rma.status = "refunded"
        rma.resolved_at = datetime.now(UTC)

        if payload.inspection_grade in {"A_new", "B_open_box"}:
            self.inv_svc.apply_stock_change(
                product_id=rma.product_id,
                warehouse_id=rma.warehouse_id,
                quantity_delta=rma.quantity,
                movement_type=StockMovementType.RETURN_IN,
                reference_type="rma_request",
                reference_id=rma.id,
                reference_number=rma.rma_number,
                notes=f"Restocked ({payload.inspection_grade})",
                actor=actor,
            )

        customer = self.customer_repo.get_or_404(rma.customer_id)
        customer.outstanding_balance = max(
            customer.outstanding_balance - payload.refund_amount,
            customer.outstanding_balance * 0,
        )
        self.db.commit()
        self.db.refresh(rma)
        return rma
