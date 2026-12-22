"""Economic Order Quantity (EOQ) & Reorder Point (ROP) Optimization Engine."""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository

SERVICE_LEVEL_Z_SCORES: dict[str, float] = {
    "90%": 1.282,
    "95%": 1.645,
    "97%": 1.881,
    "98%": 2.054,
    "99%": 2.326,
    "99.5%": 2.576,
}


class EOQOptimizer:
    """Calculates optimal Economic Order Quantity, Reorder Point, and holding/ordering costs."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)

    def calculate_for_product(
        self,
        product_id: int,
        *,
        annual_demand: float,
        ordering_cost: float = 50.0,
        holding_cost_rate: float = 0.20,
        service_level: str = "95%",
        demand_std_daily: float = 1.5,
    ) -> dict[str, Any]:
        """Compute EOQ, ROP, safety stock, and annual cost breakdown for a SKU."""
        product = self.product_repo.get_or_404(product_id)
        unit_cost = max(0.01, float(product.purchase_price))
        holding_cost_per_unit = max(0.01, unit_cost * holding_cost_rate)

        if annual_demand <= 0:
            annual_demand = max(12.0, float(product.reorder_quantity * 6))

        eoq = math.sqrt((2.0 * annual_demand * ordering_cost) / holding_cost_per_unit)
        eoq_rounded = max(1, int(round(eoq)))

        z_score = SERVICE_LEVEL_Z_SCORES.get(service_level, 1.645)
        lead_time = max(1, product.lead_time_days)
        safety_stock = int(round(z_score * demand_std_daily * math.sqrt(lead_time)))
        daily_demand = annual_demand / 365.0
        rop = int(round(daily_demand * lead_time + safety_stock))

        orders_per_year = annual_demand / eoq_rounded
        annual_ordering_cost = orders_per_year * ordering_cost
        annual_holding_cost = (eoq_rounded / 2.0 + safety_stock) * holding_cost_per_unit
        total_inventory_cost = annual_ordering_cost + annual_holding_cost

        on_hand = self.inv_repo.get_total_on_hand(product_id)

        return {
            "product_id": product.id,
            "sku": product.sku,
            "product_name": product.name,
            "unit_cost": round(unit_cost, 2),
            "annual_demand_units": round(annual_demand, 1),
            "lead_time_days": lead_time,
            "service_level": service_level,
            "z_score": z_score,
            "optimal_eoq": eoq_rounded,
            "safety_stock": safety_stock,
            "recommended_rop": rop,
            "current_configured_rop": product.reorder_level,
            "current_on_hand": on_hand,
            "orders_per_year": round(orders_per_year, 2),
            "days_between_orders": round(365.0 / max(0.01, orders_per_year), 1),
            "annual_ordering_cost": round(annual_ordering_cost, 2),
            "annual_holding_cost": round(annual_holding_cost, 2),
            "total_annual_cost": round(total_inventory_cost, 2),
        }

    def generate_eoq_sensitivity(
        self,
        *,
        annual_demand: float,
        ordering_cost: float,
        holding_cost_per_unit: float,
        optimal_eoq: int,
    ) -> list[dict[str, float]]:
        """Generate cost curve points around optimal EOQ for visualization."""
        multipliers = [0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0]
        curve: list[dict[str, float]] = []
        for mult in multipliers:
            q = max(1, int(round(optimal_eoq * mult)))
            ord_cost = (annual_demand / q) * ordering_cost
            hold_cost = (q / 2.0) * holding_cost_per_unit
            curve.append(
                {
                    "order_quantity": float(q),
                    "ordering_cost": round(ord_cost, 2),
                    "holding_cost": round(hold_cost, 2),
                    "total_cost": round(ord_cost + hold_cost, 2),
                }
            )
        return curve
