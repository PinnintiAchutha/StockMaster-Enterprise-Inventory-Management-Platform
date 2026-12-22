"""ABC/XYZ Inventory Classification Engine.

Combines Pareto annual consumption value (ABC) with demand variability
measured by Coefficient of Variation (XYZ) into a 9-cell strategic matrix.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import Product, SalesItem, StockMovement
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository

MATRIX_POLICIES: dict[str, dict[str, str]] = {
    "AX": {
        "strategy": "Just-In-Time / Automated Replenishment",
        "cycle_count_freq": "Weekly",
        "safety_stock_policy": "Low buffer (95% service level); tight vendor SLA",
    },
    "AY": {
        "strategy": "Dynamic Safety Stock & Frequent Review",
        "cycle_count_freq": "Weekly",
        "safety_stock_policy": "Moderate buffer (97% service level); trend-adjusted ROP",
    },
    "AZ": {
        "strategy": "Make-to-Order / Executive Demand Review",
        "cycle_count_freq": "Bi-weekly",
        "safety_stock_policy": "High buffer or vendor-managed consignment",
    },
    "BX": {
        "strategy": "Standard EOQ Automated Reordering",
        "cycle_count_freq": "Monthly",
        "safety_stock_policy": "Standard buffer (95% service level)",
    },
    "BY": {
        "strategy": "Periodic Review (Min-Max)",
        "cycle_count_freq": "Monthly",
        "safety_stock_policy": "Moderate buffer (93% service level)",
    },
    "BZ": {
        "strategy": "Order on Demand / Safety Threshold",
        "cycle_count_freq": "Quarterly",
        "safety_stock_policy": "Conservative buffer to prevent stockouts",
    },
    "CX": {
        "strategy": "Bulk Low-Touch Replenishment",
        "cycle_count_freq": "Quarterly",
        "safety_stock_policy": "Higher lot size, low administrative overhead",
    },
    "CY": {
        "strategy": "Periodic Bulk Review",
        "cycle_count_freq": "Semi-Annual",
        "safety_stock_policy": "Minimal monitoring, standard min-max",
    },
    "CZ": {
        "strategy": "Liquidate / Order Only on Confirmed Sale",
        "cycle_count_freq": "Annual",
        "safety_stock_policy": "Zero speculative stock; monitor for dead-stock",
    },
}


@dataclass
class ABCXYZResult:
    """Classification metrics for a single SKU."""

    product_id: int
    sku: str
    product_name: str
    annual_consumption_value: float
    cumulative_value_pct: float
    abc_class: str
    mean_daily_demand: float
    std_daily_demand: float
    cv_demand: float
    xyz_class: str
    combined_class: str
    on_hand_qty: int
    on_hand_value: float
    strategy: str
    cycle_count_freq: str


class ABCXYZAnalyzer:
    """Computes ABC/XYZ classification matrix across all active products."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)

    def analyze(self, *, lookback_days: int = 90) -> dict[str, Any]:
        """Run ABC/XYZ classification and return item breakdown + matrix summary."""
        products = self.product_repo.list_all()
        if not products:
            return {"items": [], "matrix_counts": {}, "total_consumption_value": 0.0}

        cutoff = datetime.now(UTC) - timedelta(days=lookback_days)
        movements = list(
            self.db.execute(
                select(StockMovement).where(
                    StockMovement.movement_type == StockMovementType.SALES_DISPATCH.value,
                    StockMovement.occurred_at >= cutoff,
                )
            )
            .scalars()
            .all()
        )

        daily_by_prod: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for mv in movements:
            day_key = mv.occurred_at.date().isoformat()
            daily_by_prod[mv.product_id][day_key] += abs(mv.quantity_change)

        # Fallback to SalesItem revenue if no dispatch movements exist yet
        sales_items = list(self.db.execute(select(SalesItem)).scalars().all())
        sales_rev_by_prod: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for si in sales_items:
            sales_rev_by_prod[si.product_id] += si.line_total

        raw_rows: list[dict[str, Any]] = []
        annual_scale = 365.0 / max(1, lookback_days)

        for p in products:
            inv_items = self.inv_repo.list_by_product(p.id)
            on_hand = sum(i.quantity_on_hand for i in inv_items)
            on_hand_val = float(sum((i.stock_value for i in inv_items), Decimal("0.00")))

            day_counts = daily_by_prod.get(p.id, {})
            total_units = sum(day_counts.values())
            series = np.array(
                [float(v) for v in day_counts.values()]
                + [0.0] * max(0, lookback_days - len(day_counts)),
                dtype=float,
            )
            mean_d = float(np.mean(series)) if len(series) > 0 else 0.0
            std_d = float(np.std(series)) if len(series) > 0 else 0.0
            cv = (std_d / mean_d) if mean_d > 0 else 999.0

            consumption_val = float(Decimal(total_units) * p.purchase_price) * annual_scale
            if consumption_val == 0.0 and sales_rev_by_prod.get(p.id, Decimal("0")) > 0:
                consumption_val = float(sales_rev_by_prod[p.id])
            elif consumption_val == 0.0:
                consumption_val = on_hand_val * 0.1

            if cv <= 0.5:
                xyz = "X"
            elif cv <= 1.0:
                xyz = "Y"
            else:
                xyz = "Z"

            raw_rows.append(
                {
                    "product": p,
                    "annual_val": round(consumption_val, 2),
                    "mean_d": round(mean_d, 3),
                    "std_d": round(std_d, 3),
                    "cv": round(min(cv, 99.99), 3),
                    "xyz": xyz,
                    "on_hand": on_hand,
                    "on_hand_val": round(on_hand_val, 2),
                }
            )

        raw_rows.sort(key=lambda r: r["annual_val"], reverse=True)
        total_val = sum(r["annual_val"] for r in raw_rows) or 1.0

        running = 0.0
        results: list[dict[str, Any]] = []
        matrix_counts: dict[str, int] = defaultdict(int)

        for row in raw_rows:
            running += row["annual_val"]
            cum_pct = (running / total_val) * 100.0
            if cum_pct <= 80.0:
                abc = "A"
            elif cum_pct <= 95.0:
                abc = "B"
            else:
                abc = "C"

            combined = f"{abc}{row['xyz']}"
            matrix_counts[combined] += 1
            policy = MATRIX_POLICIES[combined]
            p: Product = row["product"]

            results.append(
                {
                    "product_id": p.id,
                    "sku": p.sku,
                    "product_name": p.name,
                    "annual_consumption_value": row["annual_val"],
                    "cumulative_value_pct": round(cum_pct, 2),
                    "abc_class": abc,
                    "mean_daily_demand": row["mean_d"],
                    "std_daily_demand": row["std_d"],
                    "cv_demand": row["cv"],
                    "xyz_class": row["xyz"],
                    "combined_class": combined,
                    "on_hand_qty": row["on_hand"],
                    "on_hand_value": row["on_hand_val"],
                    "strategy": policy["strategy"],
                    "cycle_count_freq": policy["cycle_count_freq"],
                }
            )

        return {
            "items": results,
            "matrix_counts": dict(sorted(matrix_counts.items())),
            "total_consumption_value": round(sum(r["annual_val"] for r in raw_rows), 2),
            "lookback_days": lookback_days,
        }
