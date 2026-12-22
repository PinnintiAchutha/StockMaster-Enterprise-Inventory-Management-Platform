"""Warehouse Barcode Scanning Workflow Service."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models import User
from stockmaster.models.commerce_ext import BarcodeScanEvent, BarcodeScanSession
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.commerce_ext import ScanEventCreate, ScanSessionCreate


class BarcodeScannerService:
    """Manages warehouse barcode scan sessions for receiving, picking, and cycle counts."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)

    def _gen_code(self) -> str:
        return f"SCN-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def get_session_or_404(self, session_id: int) -> BarcodeScanSession:
        """Fetch scan session by ID or raise NotFoundError."""
        sess = self.db.execute(
            select(BarcodeScanSession).where(BarcodeScanSession.id == session_id)
        ).scalar_one_or_none()
        if sess is None:
            raise NotFoundError(f"Scan session #{session_id} not found.")
        return sess

    def start_session(
        self,
        payload: ScanSessionCreate,
        *,
        actor: User | None = None,
    ) -> BarcodeScanSession:
        """Open a new barcode scanning session for a warehouse."""
        self.warehouse_repo.get_or_404(payload.warehouse_id)
        sess = BarcodeScanSession(
            session_code=self._gen_code(),
            workflow_type=payload.workflow_type,
            warehouse_id=payload.warehouse_id,
            status="open",
            created_by=actor.id if actor else None,
        )
        self.db.add(sess)
        self.db.commit()
        self.db.refresh(sess)
        return sess

    def record_scan(self, session_id: int, payload: ScanEventCreate) -> BarcodeScanEvent:
        """Match a scanned barcode against products (or SKU fallback) and log event."""
        sess = self.get_session_or_404(session_id)
        if sess.status != "open":
            raise BusinessRuleError(f"Scan session '{sess.session_code}' is closed.")

        cleaned = payload.barcode_value.strip()
        product = self.product_repo.get_by_barcode(cleaned) or self.product_repo.get_by_sku(cleaned)

        event = BarcodeScanEvent(
            session_id=sess.id,
            barcode_value=cleaned,
            product_id=product.id if product else None,
            quantity=payload.quantity,
            matched=product is not None,
        )
        sess.total_scans += payload.quantity
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def close_session(self, session_id: int) -> dict[str, Any]:
        """Close a scan session and return aggregated SKU quantities."""
        sess = self.get_session_or_404(session_id)
        if sess.status != "open":
            raise BusinessRuleError("Scan session is already closed.")
        sess.status = "closed"
        sess.closed_at = datetime.now(UTC)

        events = list(
            self.db.execute(
                select(BarcodeScanEvent).where(BarcodeScanEvent.session_id == sess.id)
            )
            .scalars()
            .all()
        )
        summary: dict[int, int] = {}
        unmatched = 0
        for ev in events:
            if ev.matched and ev.product_id is not None:
                summary[ev.product_id] = summary.get(ev.product_id, 0) + ev.quantity
            else:
                unmatched += ev.quantity

        self.db.commit()
        return {
            "session_code": sess.session_code,
            "workflow_type": sess.workflow_type,
            "total_scans": sess.total_scans,
            "matched_products": summary,
            "unmatched_scans": unmatched,
        }
