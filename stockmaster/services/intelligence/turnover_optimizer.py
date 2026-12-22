"""Inventory Turnover, Days Inventory Outstanding (DIO), and Working Capital Optimizer."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models import SalesItem
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository


class InventoryTurnoverAnalyzer:
    """Computes SKU-level inventory turnover, DIO, and capital efficiency metrics."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)

    def analyze(self, *, period_days: int = 365) -> dict[str, Any]:
        """Compute turnover ratio, DIO, and working capital optimization insights."""
        sales_items = list(self.db.execute(select(SalesItem)).scalars().all())
        cogs_by_prod: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
        rev_by_prod: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))

        for si in sales_items:
            cogs_by_prod[si.product_id] += Decimal(si.quantity_ordered) * si.cost_price_at_sale
            rev_by_prod[si.product_id] += si.line_total

        annual_scale = Decimal(str(365.0 / max(1, period_days)))
        items: list[dict[str, Any]] = []
        total_inv_value = Decimal("0.00")
        total_annual_cogs = Decimal("0.00")

        for product in self.product_repo.list_all():
            inv_list = self.inv_repo.list_by_product(product.id)
            inv_val = sum((i.stock_value for i in inv_list), Decimal("0.00"))
            qty = sum(i.quantity_on_hand for i in inv_list)
            annual_cogs = cogs_by_prod.get(product.id, Decimal("0.00")) * annual_scale

            total_inv_value += inv_val
            total_annual_cogs += annual_cogs

            turnover = round(float(annual_cogs) / float(inv_val), 2) if inv_val > 0 else 0.0
            dio = round(365.0 / turnover, 1) if turnover > 0 else None

            if turnover >= 6.0:
                efficiency = "high_velocity"
            elif turnover >= 2.0:
                efficiency = "healthy"
            elif turnover > 0:
                efficiency = "slow_turning"
            else:
                efficiency = "stagnant"

            items.append(
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "product_name": product.name,
                    "on_hand_qty": qty,
                    "inventory_value": float(round(inv_val, 2)),
                    "annualized_cogs": float(round(annual_cogs, 2)),
                    "turnover_ratio": turnover,
                    "days_inventory_outstanding": dio,
                    "efficiency_class": efficiency,
                }
            )

        items.sort(key=lambda x: x["turnover_ratio"], reverse=True)
        overall_turnover = (
            round(float(total_annual_cogs) / float(total_inv_value), 2)
            if total_inv_value > 0
            else 0.0
        )
        return {
            "overall_turnover_ratio": overall_turnover,
            "overall_dio_days": round(365.0 / overall_turnover, 1) if overall_turnover > 0 else None,
            "total_inventory_value": float(round(total_inv_value, 2)),
            "items": items,
        }
