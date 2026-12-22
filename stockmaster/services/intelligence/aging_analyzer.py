"""Inventory Aging & Slow-Moving Stock Analyzer."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.models import StockMovement
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository


class InventoryAgingAnalyzer:
    """Segments on-hand inventory into aging buckets based on last outbound movement."""

    BUCKETS = [
        ("0-30 Days (Fresh)", 0, 30, 0.0),
        ("31-60 Days (Active)", 31, 60, 0.0),
        ("61-90 Days (Slowing)", 61, 90, 0.10),
        ("91-180 Days (Slow-Moving)", 91, 180, 0.25),
        ("180+ Days (Dead Stock Risk)", 181, 10000, 0.50),
    ]

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)

    def analyze(self) -> dict[str, Any]:
        """Compute aging bucket summary and SKU-level aging details."""
        now = datetime.now(UTC)

        last_sale_rows = self.db.execute(
            select(
                StockMovement.product_id,
                func.max(StockMovement.occurred_at),
            )
            .where(StockMovement.movement_type == StockMovementType.SALES_DISPATCH.value)
            .group_by(StockMovement.product_id)
        ).all()
        last_sale_map = {row[0]: row[1] for row in last_sale_rows}

        last_in_rows = self.db.execute(
            select(
                StockMovement.product_id,
                func.max(StockMovement.occurred_at),
            )
            .where(
                StockMovement.movement_type.in_(
                    [
                        StockMovementType.PURCHASE_RECEIPT.value,
                        StockMovementType.INITIAL_STOCK.value,
                    ]
                )
            )
            .group_by(StockMovement.product_id)
        ).all()
        last_in_map = {row[0]: row[1] for row in last_in_rows}

        bucket_totals: dict[str, dict[str, Any]] = {
            name: {"bucket": name, "sku_count": 0, "total_units": 0, "total_value": 0.0, "suggested_markdown_risk": 0.0}
            for name, _, _, _ in self.BUCKETS
        }
        items: list[dict[str, Any]] = []

        for product in self.product_repo.list_all():
            inv_list = self.inv_repo.list_by_product(product.id)
            qty = sum(i.quantity_on_hand for i in inv_list)
            if qty <= 0:
                continue
            val = float(sum((i.stock_value for i in inv_list), Decimal("0.00")))

            ref_dt = last_sale_map.get(product.id) or last_in_map.get(product.id) or product.created_at
            if ref_dt.tzinfo is None:
                ref_dt = ref_dt.replace(tzinfo=UTC)
            age_days = max(0, (now - ref_dt).days)

            chosen_bucket = self.BUCKETS[-1][0]
            markdown_rate = self.BUCKETS[-1][3]
            for b_name, low, high, rate in self.BUCKETS:
                if low <= age_days <= high:
                    chosen_bucket = b_name
                    markdown_rate = rate
                    break

            bucket_totals[chosen_bucket]["sku_count"] += 1
            bucket_totals[chosen_bucket]["total_units"] += qty
            bucket_totals[chosen_bucket]["total_value"] = round(
                bucket_totals[chosen_bucket]["total_value"] + val, 2
            )
            bucket_totals[chosen_bucket]["suggested_markdown_risk"] = round(
                bucket_totals[chosen_bucket]["suggested_markdown_risk"] + val * markdown_rate, 2
            )

            items.append(
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "product_name": product.name,
                    "quantity_on_hand": qty,
                    "inventory_value": round(val, 2),
                    "days_since_last_movement": age_days,
                    "aging_bucket": chosen_bucket,
                    "suggested_markdown_pct": int(markdown_rate * 100),
                }
            )

        items.sort(key=lambda x: x["days_since_last_movement"], reverse=True)
        return {
            "buckets": list(bucket_totals.values()),
            "items": items,
            "total_aged_value": round(sum(i["inventory_value"] for i in items), 2),
        }
