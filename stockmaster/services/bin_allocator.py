"""Multi-location warehouse bin putaway, picking, and bin-to-bin transfer service."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, InsufficientStockError
from stockmaster.models.fulfillment import BinInventory
from stockmaster.models.warehouse import WarehouseBin, WarehouseZone
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseBinRepository
from stockmaster.schemas.fulfillment import BinMoveRequest, BinPutawayRequest


class BinAllocatorService:
    """Manages exact bin-level putaway, picking plans, and bin-to-bin moves."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.bin_repo = WarehouseBinRepository(db)
        self.product_repo = ProductRepository(db)

    def putaway(self, payload: BinPutawayRequest) -> BinInventory:
        """Place stock into a specific warehouse bin while respecting bin capacity."""
        bin_obj = self.bin_repo.get_or_404(payload.bin_id)
        self.product_repo.get_or_404(payload.product_id)

        current_bin_total = sum(
            b.quantity
            for b in self.db.execute(
                select(BinInventory).where(BinInventory.bin_id == bin_obj.id)
            )
            .scalars()
            .all()
        )
        if current_bin_total + payload.quantity > bin_obj.capacity_units:
            raise BusinessRuleError(
                f"Bin '{bin_obj.code}' capacity exceeded "
                f"({current_bin_total + payload.quantity} > {bin_obj.capacity_units})."
            )

        rec = self.db.execute(
            select(BinInventory).where(
                BinInventory.bin_id == bin_obj.id,
                BinInventory.product_id == payload.product_id,
            )
        ).scalar_one_or_none()
        if rec is None:
            rec = BinInventory(bin_id=bin_obj.id, product_id=payload.product_id, quantity=payload.quantity)
            self.db.add(rec)
        else:
            rec.quantity += payload.quantity

        self.db.commit()
        self.db.refresh(rec)
        return rec

    def generate_pick_plan(
        self,
        warehouse_id: int,
        product_id: int,
        quantity: int,
        *,
        commit_pick: bool = False,
    ) -> list[dict[str, Any]]:
        """Generate a multi-bin picking plan prioritizing picking zones over bulk zones."""
        rows = self.db.execute(
            select(BinInventory, WarehouseBin, WarehouseZone)
            .join(WarehouseBin, WarehouseBin.id == BinInventory.bin_id)
            .join(WarehouseZone, WarehouseZone.id == WarehouseBin.zone_id)
            .where(
                WarehouseZone.warehouse_id == warehouse_id,
                BinInventory.product_id == product_id,
                BinInventory.quantity > 0,
            )
        ).all()

        # Prioritize picking zones first, then smallest sufficient bins
        sorted_rows = sorted(
            rows,
            key=lambda r: (0 if r[2].zone_type == "picking" else 1, r[0].quantity),
        )
        total_avail = sum(r[0].quantity for r in sorted_rows)
        if total_avail < quantity:
            raise InsufficientStockError(
                f"Insufficient bin stock in warehouse #{warehouse_id}. Available: {total_avail}, needed: {quantity}."
            )

        plan: list[dict[str, Any]] = []
        remaining = quantity
        for bin_inv, bin_obj, zone_obj in sorted_rows:
            if remaining <= 0:
                break
            take = min(remaining, bin_inv.quantity)
            plan.append(
                {
                    "bin_id": bin_obj.id,
                    "bin_code": bin_obj.code,
                    "zone_code": zone_obj.code,
                    "zone_type": zone_obj.zone_type,
                    "pick_quantity": take,
                }
            )
            if commit_pick:
                bin_inv.quantity -= take
            remaining -= take

        if commit_pick:
            self.db.commit()
        return plan

    def move_between_bins(self, payload: BinMoveRequest) -> dict[str, int]:
        """Move stock from one bin to another."""
        if payload.source_bin_id == payload.destination_bin_id:
            raise BusinessRuleError("Source and destination bins must be different.")
        src = self.db.execute(
            select(BinInventory).where(
                BinInventory.bin_id == payload.source_bin_id,
                BinInventory.product_id == payload.product_id,
            )
        ).scalar_one_or_none()
        if src is None or src.quantity < payload.quantity:
            raise InsufficientStockError("Insufficient stock in source bin.")

        src.quantity -= payload.quantity
        self.putaway(
            BinPutawayRequest(
                bin_id=payload.destination_bin_id,
                product_id=payload.product_id,
                quantity=payload.quantity,
            )
        )
        return {"moved_quantity": payload.quantity}
