"""Predictive Stockout, Composite Inventory Risk Scoring, and Dynamic ROP Engine."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import StockMovement
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository


class PredictiveStockoutEngine:
    """Computes days-to-stockout, stockout probability, and composite risk scores (0-100)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)

    def analyze_stockout_risk(
        self,
        *,
        lookback_days: int = 60,
        warehouse_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Evaluate every active product for predictive stockout risk and dynamic ROP."""
        cutoff = datetime.now(UTC) - timedelta(days=lookback_days)
        stmt = select(StockMovement).where(
            StockMovement.movement_type == StockMovementType.SALES_DISPATCH.value,
            StockMovement.occurred_at >= cutoff,
        )
        if warehouse_id is not None:
            stmt = stmt.where(StockMovement.warehouse_id == warehouse_id)
        movements = list(self.db.execute(stmt).scalars().all())

        daily_by_prod: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for mv in movements:
            daily_by_prod[mv.product_id][mv.occurred_at.date().isoformat()] += abs(mv.quantity_change)

        results: list[dict[str, Any]] = []
        for product in self.product_repo.list_all():
            inv_items = self.inv_repo.list_by_product(product.id)
            if warehouse_id is not None:
                inv_items = [i for i in inv_items if i.warehouse_id == warehouse_id]
            available = sum(i.quantity_available for i in inv_items)
            incoming = sum(i.quantity_incoming for i in inv_items)

            day_map = daily_by_prod.get(product.id, {})
            series = np.array(
                [float(v) for v in day_map.values()] + [0.0] * max(0, lookback_days - len(day_map)),
                dtype=float,
            )
            mean_daily = float(np.mean(series)) if len(series) > 0 else 0.0
            std_daily = float(np.std(series)) if len(series) > 0 else 0.0

            days_to_stockout = round(available / mean_daily, 1) if mean_daily > 0 else None
            lead_time = max(1, product.lead_time_days)
            expected_lt_demand = mean_daily * lead_time
            lt_std = std_daily * math.sqrt(lead_time)

            # Z-score approximation for stockout probability during lead time
            if available <= 0:
                stockout_prob = 1.0
            elif lt_std > 0:
                z = (available - expected_lt_demand) / lt_std
                stockout_prob = round(0.5 * (1.0 - math.erf(z / math.sqrt(2.0))), 3)
            else:
                stockout_prob = 1.0 if available < expected_lt_demand else 0.0

            # Composite Risk Score (0-100)
            risk_score = stockout_prob * 60.0
            if available <= 0:
                risk_score += 30.0
            elif available <= product.min_stock:
                risk_score += 20.0
            elif available <= product.reorder_level:
                risk_score += 10.0
            if incoming == 0 and available <= product.reorder_level:
                risk_score += 10.0
            risk_score = round(min(100.0, risk_score), 1)

            dynamic_rop = int(round(expected_lt_demand + 1.65 * lt_std))
            risk_tier = (
                "critical"
                if risk_score >= 75
                else ("high" if risk_score >= 50 else ("medium" if risk_score >= 25 else "low"))
            )

            results.append(
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "product_name": product.name,
                    "available_stock": available,
                    "incoming_stock": incoming,
                    "mean_daily_demand": round(mean_daily, 3),
                    "days_to_stockout": days_to_stockout,
                    "lead_time_days": lead_time,
                    "stockout_probability": stockout_prob,
                    "risk_score": risk_score,
                    "risk_tier": risk_tier,
                    "dynamic_reorder_point": max(product.min_stock, dynamic_rop),
                }
            )

        results.sort(key=lambda r: r["risk_score"], reverse=True)
        return results
