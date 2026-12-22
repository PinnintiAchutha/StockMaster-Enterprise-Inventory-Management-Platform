"""Shelf-life monitoring, batch quarantine, and expired stock write-off service."""

from __future__ import annotations

import secrets
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models import ProductBatch, User
from stockmaster.models.valuation import BatchQuarantine
from stockmaster.schemas.valuation import QuarantineCreate
from stockmaster.services.inventory_service import InventoryService


class ShelfLifeService:
    """Monitors perishable shelf-life percentages and manages batch quarantine holds."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.inv_svc = InventoryService(db)

    def _gen_number(self) -> str:
        return f"QRN-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def get_shelf_life_report(self) -> list[dict[str, Any]]:
        """Compute remaining shelf-life days and percentage for active perishable batches."""
        batches = list(
            self.db.execute(
                select(ProductBatch).where(
                    ProductBatch.is_active.is_(True),
                    ProductBatch.remaining_quantity > 0,
                    ProductBatch.expiry_date.is_not(None),
                )
            )
            .scalars()
            .all()
        )
        today = date.today()
        report: list[dict[str, Any]] = []
        for b in batches:
            assert b.expiry_date is not None
            days_left = (b.expiry_date - today).days
            if b.manufacturing_date:
                total_life = max(1, (b.expiry_date - b.manufacturing_date).days)
                pct_remaining = round(max(0.0, min(100.0, (days_left / total_life) * 100.0)), 1)
            else:
                pct_remaining = 0.0 if days_left <= 0 else 100.0
            status = "expired" if days_left <= 0 else ("critical" if days_left <= 15 else ("warning" if days_left <= 30 else "healthy"))
            report.append(
                {
                    "batch_id": b.id,
                    "batch_number": b.batch_number,
                    "product_id": b.product_id,
                    "warehouse_id": b.warehouse_id,
                    "remaining_quantity": b.remaining_quantity,
                    "expiry_date": b.expiry_date.isoformat(),
                    "days_remaining": days_left,
                    "shelf_life_remaining_pct": pct_remaining,
                    "status": status,
                }
            )
        report.sort(key=lambda r: r["days_remaining"])
        return report

    def quarantine_batch(self, payload: QuarantineCreate, *, actor: User | None = None) -> BatchQuarantine:
        """Place units from a batch into quarantine hold."""
        batch = self.db.execute(select(ProductBatch).where(ProductBatch.id == payload.batch_id)).scalar_one_or_none()
        if batch is None:
            raise NotFoundError(f"Batch #{payload.batch_id} not found.")
        if payload.quantity > batch.remaining_quantity:
            raise BusinessRuleError("Quarantine quantity exceeds remaining batch quantity.")

        batch.remaining_quantity -= payload.quantity
        q = BatchQuarantine(
            quarantine_number=self._gen_number(),
            batch_id=batch.id,
            quarantined_quantity=payload.quantity,
            reason=payload.reason,
            status="quarantined",
            created_by=actor.id if actor else None,
        )
        self.db.add(q)
        self.db.commit()
        self.db.refresh(q)
        return q

    def resolve_quarantine(
        self,
        quarantine_id: int,
        *,
        action: str,
        notes: str | None = None,
        actor: User | None = None,
    ) -> BatchQuarantine:
        """Release quarantined stock back to batch or write it off as damage/loss."""
        q = self.db.execute(select(BatchQuarantine).where(BatchQuarantine.id == quarantine_id)).scalar_one_or_none()
        if q is None:
            raise NotFoundError(f"Quarantine #{quarantine_id} not found.")
        if q.status != "quarantined":
            raise BusinessRuleError("Quarantine record is already resolved.")

        batch = self.db.execute(select(ProductBatch).where(ProductBatch.id == q.batch_id)).scalar_one()
        if action == "release":
            batch.remaining_quantity += q.quarantined_quantity
            q.status = "released"
        elif action == "write_off":
            self.inv_svc.apply_stock_change(
                product_id=batch.product_id,
                warehouse_id=batch.warehouse_id,
                quantity_delta=-q.quarantined_quantity,
                movement_type=StockMovementType.DAMAGE_LOSS,
                unit_cost=batch.unit_cost,
                batch_id=batch.id,
                reference_type="batch_quarantine",
                reference_id=q.id,
                reference_number=q.quarantine_number,
                notes=notes or q.reason,
                actor=actor,
            )
            q.status = "written_off"
        else:
            raise BusinessRuleError("Action must be 'release' or 'write_off'.")

        q.resolved_at = datetime.now(UTC)
        q.resolution_notes = notes
        self.db.commit()
        self.db.refresh(q)
        return q
