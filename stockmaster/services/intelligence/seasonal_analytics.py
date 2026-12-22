"""Seasonal Sales Analytics & Purchase Spend Forecasting Engine."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import PurchaseOrderStatus, SalesOrderStatus
from stockmaster.models import PurchaseOrder, SalesOrder


class SeasonalAnalyticsService:
    """Computes day-of-week / monthly seasonality indices and local purchase forecasts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_sales_seasonality(self) -> dict[str, Any]:
        """Calculate day-of-week and monthly sales seasonality indices from actual orders."""
        orders = list(
            self.db.execute(
                select(SalesOrder).where(
                    SalesOrder.is_deleted.is_(False),
                    SalesOrder.status != SalesOrderStatus.CANCELLED.value,
                )
            )
            .scalars()
            .all()
        )
        if not orders:
            return {"weekday_index": {}, "month_index": {}, "total_orders_analyzed": 0}

        by_weekday: dict[int, float] = defaultdict(float)
        by_month: dict[int, float] = defaultdict(float)
        for o in orders:
            by_weekday[o.order_date.weekday()] += float(o.total_amount)
            by_month[o.order_date.month] += float(o.total_amount)

        weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        avg_wd = sum(by_weekday.values()) / max(1, len(by_weekday))
        weekday_index = {
            weekday_names[d]: round(by_weekday.get(d, 0.0) / avg_wd, 3) if avg_wd > 0 else 0.0
            for d in range(7)
        }

        avg_mo = sum(by_month.values()) / max(1, len(by_month))
        month_index = {
            str(m): round(by_month.get(m, 0.0) / avg_mo, 3) if avg_mo > 0 else 0.0
            for m in range(1, 13)
            if m in by_month
        }

        return {
            "weekday_index": weekday_index,
            "month_index": month_index,
            "total_orders_analyzed": len(orders),
        }

    def forecast_purchase_spend(self, *, months_ahead: int = 6) -> dict[str, Any]:
        """Project future monthly procurement spend using local linear regression."""
        pos = list(
            self.db.execute(
                select(PurchaseOrder).where(
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.status != PurchaseOrderStatus.CANCELLED.value,
                )
            )
            .scalars()
            .all()
        )
        by_month: dict[str, float] = defaultdict(float)
        for p in pos:
            by_month[p.order_date.strftime("%Y-%m")] += float(p.total_amount)

        sorted_months = sorted(by_month.keys())
        values = [by_month[m] for m in sorted_months]
        if not values:
            return {"historical": [], "forecast": [], "projected_total": 0.0}

        arr = np.array(values, dtype=float)
        x = np.arange(len(arr), dtype=float)
        if len(arr) >= 2:
            slope, intercept = np.polyfit(x, arr, 1)
        else:
            slope, intercept = 0.0, float(arr[0])

        today = date.today().replace(day=1)
        forecast_points: list[dict[str, Any]] = []
        for i in range(1, months_ahead + 1):
            future_month = (today + timedelta(days=32 * i)).strftime("%Y-%m")
            pred = max(0.0, float(slope * (len(arr) + i - 1) + intercept))
            forecast_points.append({"month": future_month, "predicted_spend": round(pred, 2)})

        return {
            "historical": [{"month": m, "actual_spend": round(by_month[m], 2)} for m in sorted_months],
            "forecast": forecast_points,
            "projected_total": round(sum(p["predicted_spend"] for p in forecast_points), 2),
        }
