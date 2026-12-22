"""Supplier Lead-Time Forecasting & Dead Stock Disposition Engines."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.procurement_ext import SupplierLeadTimeLog
from stockmaster.repositories.partner_repo import SupplierRepository
from stockmaster.services.analytics_service import AnalyticsService


class LeadTimeForecaster:
    """Forecasts expected supplier delivery lead times using EWMA over historical logs."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.supplier_repo = SupplierRepository(db)

    def forecast_supplier(self, supplier_id: int, *, alpha: float = 0.4) -> dict[str, Any]:
        """Compute EWMA lead-time forecast and 95th-percentile buffer days."""
        sup = self.supplier_repo.get_or_404(supplier_id)
        logs = list(
            self.db.execute(
                select(SupplierLeadTimeLog)
                .where(SupplierLeadTimeLog.supplier_id == supplier_id)
                .order_by(SupplierLeadTimeLog.recorded_at.asc())
            )
            .scalars()
            .all()
        )
        if not logs:
            return {
                "supplier_id": sup.id,
                "supplier_name": sup.name,
                "observations": 0,
                "forecast_lead_time_days": 7.0,
                "recommended_buffer_days": 2,
                "reliability_trend": "insufficient_data",
            }

        actuals = [float(log.actual_days) for log in logs]
        ewma = actuals[0]
        for val in actuals[1:]:
            ewma = alpha * val + (1.0 - alpha) * ewma

        std_days = float(np.std(actuals)) if len(actuals) > 1 else 0.0
        buffer_days = int(round(1.65 * std_days))
        trend = (
            "degrading"
            if len(actuals) >= 2 and actuals[-1] > np.mean(actuals)
            else "stable_or_improving"
        )

        return {
            "supplier_id": sup.id,
            "supplier_name": sup.name,
            "observations": len(logs),
            "forecast_lead_time_days": round(ewma, 2),
            "recommended_buffer_days": buffer_days,
            "reliability_trend": trend,
        }


class DeadStockDispositionEngine:
    """Recommends financial disposition actions (markdown, RTV, bundle, write-off) for dead stock."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.analytics = AnalyticsService(db)

    def generate_disposition_plan(self, *, days: int = 90) -> dict[str, Any]:
        """Classify dead stock into actionable recovery strategies."""
        dead_items = self.analytics.get_dead_stock_products(days=days)
        plan: list[dict[str, Any]] = []
        total_tied_up = Decimal("0.00")
        estimated_recovery = Decimal("0.00")

        for item in dead_items:
            val = Decimal(str(item["tied_up_value"]))
            total_tied_up += val
            if val >= Decimal("1000.00"):
                action = "Return to Vendor (RTV) / Wholesale Liquidation"
                recovery_rate = Decimal("0.70")
            elif val >= Decimal("250.00"):
                action = "Promotional Bundle / 30% Markdown"
                recovery_rate = Decimal("0.65")
            else:
                action = "Clearance Sale (50% Off) or Write-Off"
                recovery_rate = Decimal("0.40")

            rec_val = round(val * recovery_rate, 2)
            estimated_recovery += rec_val
            plan.append(
                {
                    **item,
                    "recommended_action": action,
                    "expected_recovery_value": float(rec_val),
                }
            )

        return {
            "dead_sku_count": len(plan),
            "total_tied_up_capital": float(round(total_tied_up, 2)),
            "estimated_recovery_value": float(round(estimated_recovery, 2)),
            "items": plan,
        }
