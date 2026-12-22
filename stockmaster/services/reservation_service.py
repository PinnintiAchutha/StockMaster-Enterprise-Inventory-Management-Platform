"""Stock Reservation management service with priority and TTL expiration."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, InsufficientStockError, NotFoundError
from stockmaster.models.fulfillment import StockReservation
from stockmaster.models.user import User
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.fulfillment import StockReservationCreate


class ReservationService:
    """Manages explicit stock reservations, releases, fulfillments, and TTL expiry."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.inv_repo = InventoryRepository(db)
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)

    def _gen_number(self) -> str:
        return f"RES-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def get_or_404(self, reservation_id: int) -> StockReservation:
        """Fetch reservation by ID or raise NotFoundError."""
        res = self.db.execute(
            select(StockReservation).where(StockReservation.id == reservation_id)
        ).scalar_one_or_none()
        if res is None:
            raise NotFoundError(f"Reservation #{reservation_id} not found.")
        return res

    def create_reservation(
        self,
        payload: StockReservationCreate,
        *,
        actor: User | None = None,
    ) -> StockReservation:
        """Reserve available stock in a warehouse with optional TTL."""
        product = self.product_repo.get_or_404(payload.product_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)
        inv = self.inv_repo.get_by_product_warehouse(product.id, payload.warehouse_id)
        available = inv.quantity_available if inv else 0
        if available < payload.quantity:
            raise InsufficientStockError(
                f"Insufficient available stock for '{product.sku}'. Available: {available}, requested: {payload.quantity}."
            )

        assert inv is not None
        inv.quantity_reserved += payload.quantity
        expires_at = (
            datetime.now(UTC) + timedelta(hours=payload.ttl_hours)
            if payload.ttl_hours is not None
            else None
        )
        res = StockReservation(
            reservation_number=self._gen_number(),
            product_id=product.id,
            warehouse_id=payload.warehouse_id,
            sales_order_id=payload.sales_order_id,
            quantity=payload.quantity,
            priority=payload.priority,
            status="active",
            expires_at=expires_at,
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        self.db.add(res)
        self.db.commit()
        self.db.refresh(res)
        return res

    def release_reservation(self, reservation_id: int) -> StockReservation:
        """Release an active reservation back into available stock."""
        res = self.get_or_404(reservation_id)
        if res.status != "active":
            raise BusinessRuleError(f"Reservation '{res.reservation_number}' is not active.")
        inv = self.inv_repo.get_by_product_warehouse(res.product_id, res.warehouse_id)
        if inv is not None:
            inv.quantity_reserved = max(0, inv.quantity_reserved - res.quantity)
        res.status = "released"
        res.released_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(res)
        return res

    def fulfill_reservation(self, reservation_id: int) -> StockReservation:
        """Mark a reservation as fulfilled."""
        res = self.get_or_404(reservation_id)
        if res.status != "active":
            raise BusinessRuleError(f"Reservation '{res.reservation_number}' is not active.")
        inv = self.inv_repo.get_by_product_warehouse(res.product_id, res.warehouse_id)
        if inv is not None:
            inv.quantity_reserved = max(0, inv.quantity_reserved - res.quantity)
        res.status = "fulfilled"
        self.db.commit()
        self.db.refresh(res)
        return res

    def expire_stale_reservations(self) -> int:
        """Release all active reservations whose expires_at timestamp has passed."""
        now = datetime.now(UTC)
        active = list(
            self.db.execute(
                select(StockReservation).where(
                    StockReservation.status == "active",
                    StockReservation.expires_at.is_not(None),
                )
            )
            .scalars()
            .all()
        )
        expired_count = 0
        for res in active:
            exp = res.expires_at
            if exp is not None:
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=UTC)
                if exp <= now:
                    inv = self.inv_repo.get_by_product_warehouse(res.product_id, res.warehouse_id)
                    if inv is not None:
                        inv.quantity_reserved = max(0, inv.quantity_reserved - res.quantity)
                    res.status = "expired"
                    res.released_at = now
                    expired_count += 1
        self.db.commit()
        return expired_count
