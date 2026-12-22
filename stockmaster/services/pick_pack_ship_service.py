"""Pick-Pack-Ship Sales Fulfillment Workflow Service."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import SalesOrderStatus
from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models import User
from stockmaster.models.rma_fulfillment import FulfillmentWave
from stockmaster.repositories.sales_repo import SalesOrderRepository
from stockmaster.schemas.rma_fulfillment import FulfillmentWaveCreate


class PickPackShipService:
    """Manages warehouse Pick -> Pack -> Ship lifecycle for SalesOrders."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.so_repo = SalesOrderRepository(db)

    def _gen_number(self) -> str:
        return f"WAV-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def get_or_404(self, wave_id: int) -> FulfillmentWave:
        """Fetch fulfillment wave by ID or raise NotFoundError."""
        wave = self.db.execute(
            select(FulfillmentWave).where(FulfillmentWave.id == wave_id)
        ).scalar_one_or_none()
        if wave is None:
            raise NotFoundError(f"Fulfillment wave #{wave_id} not found.")
        return wave

    def start_wave(
        self,
        payload: FulfillmentWaveCreate,
        *,
        actor: User | None = None,
    ) -> FulfillmentWave:
        """Initiate a picking wave for a confirmed sales order."""
        so = self.so_repo.get_or_404(payload.sales_order_id)
        if so.status == SalesOrderStatus.CANCELLED.value:
            raise BusinessRuleError("Cannot start fulfillment for a cancelled sales order.")

        wave = FulfillmentWave(
            wave_number=self._gen_number(),
            sales_order_id=so.id,
            warehouse_id=so.warehouse_id,
            status="picking",
            picker_id=actor.id if actor else None,
            created_by=actor.id if actor else None,
            notes=payload.notes,
        )
        so.status = SalesOrderStatus.PROCESSING.value
        self.db.add(wave)
        self.db.commit()
        self.db.refresh(wave)
        return wave

    def mark_picked(self, wave_id: int, *, actor: User | None = None) -> FulfillmentWave:
        """Mark a wave as picked and advance to packing."""
        wave = self.get_or_404(wave_id)
        if wave.status != "picking":
            raise BusinessRuleError(f"Wave '{wave.wave_number}' is not in picking stage.")
        wave.status = "packing"
        wave.picked_at = datetime.now(UTC)
        if actor:
            wave.picker_id = actor.id
        self.db.commit()
        self.db.refresh(wave)
        return wave

    def mark_packed(self, wave_id: int, *, actor: User | None = None) -> FulfillmentWave:
        """Mark a wave as packed and ready to ship."""
        wave = self.get_or_404(wave_id)
        if wave.status != "packing":
            raise BusinessRuleError(f"Wave '{wave.wave_number}' is not in packing stage.")
        wave.status = "packed"
        wave.packed_at = datetime.now(UTC)
        if actor:
            wave.packer_id = actor.id
        self.db.commit()
        self.db.refresh(wave)
        return wave

    def mark_shipped(
        self,
        wave_id: int,
        *,
        carrier: str,
        tracking_number: str,
    ) -> FulfillmentWave:
        """Mark a packed wave as shipped with carrier and tracking number."""
        wave = self.get_or_404(wave_id)
        if wave.status != "packed":
            raise BusinessRuleError(f"Wave '{wave.wave_number}' must be packed before shipping.")
        wave.status = "shipped"
        wave.carrier = carrier.strip()
        wave.tracking_number = tracking_number.strip()
        wave.shipped_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(wave)
        return wave
