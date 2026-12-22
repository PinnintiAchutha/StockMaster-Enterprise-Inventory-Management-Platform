"""Supplier Lead-Time Tracking & Variance Analytics Service."""

from __future__ import annotations

from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.procurement_ext import SupplierLeadTimeLog
from stockmaster.repositories.partner_repo import SupplierRepository
from stockmaster.schemas.procurement_ext import LeadTimeLogCreate


class SupplierLeadTimeService:
    """Tracks supplier lead-time accuracy, variance, and safety-stock buffer days."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.supplier_repo = SupplierRepository(db)

    def record_lead_time(self, payload: LeadTimeLogCreate) -> SupplierLeadTimeLog:
        """Record an expected vs actual supplier delivery lead time."""
        self.supplier_repo.get_or_404(payload.supplier_id)
        variance = payload.actual_days - payload.expected_days
        log = SupplierLeadTimeLog(
            supplier_id=payload.supplier_id,
            product_id=payload.product_id,
            purchase_order_id=payload.purchase_order_id,
            expected_days=payload.expected_days,
            actual_days=payload.actual_days,
            variance_days=variance,
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log

    def get_supplier_lead_time_stats(self, supplier_id: int) -> dict[str, Any]:
        """Compute average actual lead time, std deviation, and on-time percentage."""
        sup = self.supplier_repo.get_or_404(supplier_id)
        logs = list(
            self.db.execute(
                select(SupplierLeadTimeLog).where(SupplierLeadTimeLog.supplier_id == supplier_id)
            )
            .scalars()
            .all()
        )
        if not logs:
            return {
                "supplier_id": sup.id,
                "supplier_name": sup.name,
                "observations": 0,
                "avg_expected_days": 0.0,
                "avg_actual_days": 0.0,
                "lead_time_std_days": 0.0,
                "on_time_pct": 100.0,
            }

        expected = np.array([log.expected_days for log in logs], dtype=float)
        actual = np.array([log.actual_days for log in logs], dtype=float)
        on_time = sum(1 for log in logs if log.actual_days <= log.expected_days)

        return {
            "supplier_id": sup.id,
            "supplier_name": sup.name,
            "observations": len(logs),
            "avg_expected_days": round(float(np.mean(expected)), 2),
            "avg_actual_days": round(float(np.mean(actual)), 2),
            "lead_time_std_days": round(float(np.std(actual)), 2),
            "on_time_pct": round((on_time / len(logs)) * 100.0, 2),
        }
