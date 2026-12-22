"""Price Elasticity, Margin Optimization, and Discount Impact Analyzer."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.repositories.product_repo import ProductRepository


class MarginOptimizer:
    """Analyzes product gross margins, markup percentages, and discount sensitivity."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)

    def analyze_catalog_margins(self, *, min_target_margin_pct: float = 20.0) -> dict[str, Any]:
        """Audit all active products against a target gross margin percentage."""
        products = self.product_repo.list_all()
        items: list[dict[str, Any]] = []
        below_target_count = 0

        for p in products:
            cost = float(p.purchase_price)
            sell = float(p.selling_price)
            profit_unit = sell - cost
            margin_pct = (profit_unit / sell) * 100.0 if sell > 0 else 0.0
            markup_pct = (profit_unit / cost) * 100.0 if cost > 0 else 0.0
            below_target = margin_pct < min_target_margin_pct
            if below_target:
                below_target_count += 1

            recommended_price = (
                round(cost / (1.0 - (min_target_margin_pct / 100.0)), 2)
                if min_target_margin_pct < 100.0
                else sell
            )

            items.append(
                {
                    "product_id": p.id,
                    "sku": p.sku,
                    "product_name": p.name,
                    "purchase_price": round(cost, 2),
                    "selling_price": round(sell, 2),
                    "unit_profit": round(profit_unit, 2),
                    "margin_percent": round(margin_pct, 2),
                    "markup_percent": round(markup_pct, 2),
                    "below_target": below_target,
                    "recommended_min_price": max(round(sell, 2), recommended_price) if below_target else round(sell, 2),
                }
            )

        items.sort(key=lambda x: x["margin_percent"])
        avg_margin = round(sum(i["margin_percent"] for i in items) / len(items), 2) if items else 0.0
        return {
            "target_margin_percent": min_target_margin_pct,
            "average_margin_percent": avg_margin,
            "below_target_count": below_target_count,
            "items": items,
        }

    def simulate_discount_impact(
        self,
        product_id: int,
        *,
        discount_percent: float,
        expected_volume_lift_percent: float,
        baseline_units: int = 100,
    ) -> dict[str, Any]:
        """Simulate net profit impact of a promotional discount with expected volume lift."""
        product = self.product_repo.get_or_404(product_id)
        cost = Decimal(str(product.purchase_price))
        base_price = Decimal(str(product.selling_price))
        promo_price = base_price * (Decimal("1") - Decimal(str(discount_percent)) / Decimal("100"))

        base_revenue = base_price * baseline_units
        base_profit = (base_price - cost) * baseline_units

        promo_units = int(round(baseline_units * (1.0 + expected_volume_lift_percent / 100.0)))
        promo_revenue = promo_price * promo_units
        promo_profit = (promo_price - cost) * promo_units

        return {
            "product_id": product.id,
            "sku": product.sku,
            "baseline_units": baseline_units,
            "baseline_profit": float(round(base_profit, 2)),
            "baseline_revenue": float(round(base_revenue, 2)),
            "promo_price": float(round(promo_price, 2)),
            "promo_units": promo_units,
            "promo_revenue": float(round(promo_revenue, 2)),
            "promo_profit": float(round(promo_profit, 2)),
            "net_profit_delta": float(round(promo_profit - base_profit, 2)),
            "is_profitable": promo_profit >= base_profit,
        }
