"""Backorder queue and automatic fulfillment allocation service."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models.fulfillment import Backorder
from stockmaster.models.user import User
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.partner_repo import CustomerRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.fulfillment import BackorderCreate


class BackorderService:
    """Manages customer backorders and FIFO auto-fulfillment against incoming stock."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.inv_repo = InventoryRepository(db)
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.customer_repo = CustomerRepository(db)

    def _gen_number(self) -> str:
        return f"BO-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def get_or_404(self, backorder_id: int) -> Backorder:
        """Fetch backorder by ID or raise NotFoundError."""
        bo = self.db.execute(select(Backorder).where(Backorder.id == backorder_id)).scalar_one_or_none()
        if bo is None:
            raise NotFoundError(f"Backorder #{backorder_id} not found.")
        return bo

    def create_backorder(self, payload: BackorderCreate, *, actor: User | None = None) -> Backorder:
        """Register a new customer backorder."""
        self.product_repo.get_or_404(payload.product_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)
        self.customer_repo.get_or_404(payload.customer_id)

        bo = Backorder(
            backorder_number=self._gen_number(),
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            customer_id=payload.customer_id,
            sales_order_id=payload.sales_order_id,
            quantity_requested=payload.quantity_requested,
            status="open",
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        self.db.add(bo)
        self.db.commit()
        self.db.refresh(bo)
        return bo

    def allocate_available_stock(self, product_id: int, warehouse_id: int) -> dict[str, Any]:
        """Allocate available warehouse stock to open backorders in FIFO creation order."""
        inv = self.inv_repo.get_by_product_warehouse(product_id, warehouse_id)
        available = inv.quantity_available if inv else 0
        if available <= 0 or inv is None:
            return {"allocated_units": 0, "orders_updated": 0}

        open_bos = list(
            self.db.execute(
                select(Backorder)
                .where(
                    Backorder.product_id == product_id,
                    Backorder.warehouse_id == warehouse_id,
                    Backorder.status.in_(["open", "partially_fulfilled"]),
                )
                .order_by(Backorder.created_at.asc())
            )
            .scalars()
            .all()
        )

        allocated_total = 0
        orders_updated = 0
        for bo in open_bos:
            if available <= 0:
                break
            needed = bo.quantity_remaining
            if needed <= 0:
                continue
            take = min(available, needed)
            bo.quantity_fulfilled += take
            inv.quantity_reserved += take
            available -= take
            allocated_total += take
            orders_updated += 1
            bo.status = "fulfilled" if bo.quantity_remaining == 0 else "partially_fulfilled"

        self.db.commit()
        return {"allocated_units": allocated_total, "orders_updated": orders_updated}

    def cancel_backorder(self, backorder_id: int) -> Backorder:
        """Cancel an open backorder."""
        bo = self.get_or_404(backorder_id)
        if bo.status == "fulfilled":
            raise BusinessRuleError("Cannot cancel a fulfilled backorder.")
        bo.status = "cancelled"
        self.db.commit()
        self.db.refresh(bo)
        return bo
