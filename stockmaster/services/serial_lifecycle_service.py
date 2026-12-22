"""Serial Number Lifecycle & Warranty Tracking Service."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import NotFoundError
from stockmaster.models.batch import SerialNumber
from stockmaster.models.valuation import SerialLifecycleEvent
from stockmaster.schemas.valuation import SerialEventCreate

EVENT_TO_STATUS: dict[str, str] = {
    "received": "in_stock",
    "transferred": "in_stock",
    "sold": "sold",
    "returned": "in_stock",
    "repaired": "in_repair",
    "scrapped": "scrapped",
}


class SerialLifecycleService:
    """Tracks full lifecycle history and warranty status for serialized units."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_serial_or_404(self, serial_id: int) -> SerialNumber:
        """Fetch a SerialNumber by ID or raise NotFoundError."""
        serial = self.db.execute(select(SerialNumber).where(SerialNumber.id == serial_id)).scalar_one_or_none()
        if serial is None:
            raise NotFoundError(f"Serial number #{serial_id} not found.")
        return serial

    def record_event(self, serial_id: int, payload: SerialEventCreate) -> SerialLifecycleEvent:
        """Append a lifecycle event and update the serial number's current status/warehouse."""
        serial = self.get_serial_or_404(serial_id)
        serial.status = EVENT_TO_STATUS[payload.event_type]
        if payload.warehouse_id is not None:
            serial.warehouse_id = payload.warehouse_id

        event = SerialLifecycleEvent(
            serial_id=serial.id,
            event_type=payload.event_type,
            warehouse_id=payload.warehouse_id,
            reference_number=payload.reference_number,
            notes=payload.notes,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def get_history(self, serial_id: int) -> dict[str, Any]:
        """Return serial metadata, warranty status, and chronological lifecycle events."""
        serial = self.get_serial_or_404(serial_id)
        events = list(
            self.db.execute(
                select(SerialLifecycleEvent)
                .where(SerialLifecycleEvent.serial_id == serial_id)
                .order_by(SerialLifecycleEvent.occurred_at.asc())
            )
            .scalars()
            .all()
        )
        warranty_active = (
            serial.warranty_expiry is not None and serial.warranty_expiry >= date.today()
        )
        return {
            "serial_id": serial.id,
            "serial_number": serial.serial_number,
            "product_id": serial.product_id,
            "status": serial.status,
            "warranty_expiry": serial.warranty_expiry.isoformat() if serial.warranty_expiry else None,
            "warranty_active": warranty_active,
            "events": [
                {
                    "id": e.id,
                    "event_type": e.event_type,
                    "warehouse_id": e.warehouse_id,
                    "reference_number": e.reference_number,
                    "notes": e.notes,
                    "occurred_at": e.occurred_at.isoformat(),
                }
                for e in events
            ],
        }
