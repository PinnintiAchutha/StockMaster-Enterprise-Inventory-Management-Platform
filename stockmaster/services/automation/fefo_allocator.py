"""FEFO (First-Expired-First-Out) Batch Allocation Engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from stockmaster.core.exceptions import InsufficientStockError
from stockmaster.repositories.inventory_repo import ProductBatchRepository


@dataclass
class BatchAllocation:
    """Represents units allocated from a specific batch."""

    batch_id: int
    batch_number: str
    expiry_date: date | None
    allocated_quantity: int


class FEFOAllocator:
    """Allocates perishable stock from non-expired batches in earliest-expiry order."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.batch_repo = ProductBatchRepository(db)

    def allocate(
        self,
        product_id: int,
        warehouse_id: int,
        quantity: int,
        *,
        allow_expired: bool = False,
        commit_deduction: bool = False,
    ) -> list[BatchAllocation]:
        """Compute FEFO batch allocation for a requested dispatch quantity."""
        batches = self.batch_repo.list_active_fifo(product_id, warehouse_id)
        today = date.today()
        eligible = [
            b
            for b in batches
            if allow_expired or b.expiry_date is None or b.expiry_date >= today
        ]

        total_avail = sum(b.remaining_quantity for b in eligible)
        if total_avail < quantity:
            raise InsufficientStockError(
                f"Insufficient non-expired batch stock for product #{product_id}. "
                f"Available: {total_avail}, requested: {quantity}."
            )

        allocations: list[BatchAllocation] = []
        remaining = quantity
        for batch in eligible:
            if remaining <= 0:
                break
            take = min(remaining, batch.remaining_quantity)
            allocations.append(
                BatchAllocation(
                    batch_id=batch.id,
                    batch_number=batch.batch_number,
                    expiry_date=batch.expiry_date,
                    allocated_quantity=take,
                )
            )
            if commit_deduction:
                batch.remaining_quantity -= take
            remaining -= take

        if commit_deduction:
            self.db.flush()

        return allocations
