"""Cycle Count Scheduling & Variance Analysis Service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.services.intelligence.abc_xyz import ABCXYZAnalyzer


class CycleCountPlanner:
    """Generates prioritized warehouse cycle count schedules based on ABC/XYZ & count age."""

    FREQUENCY_DAYS: dict[str, int] = {
        "A": 14,
        "B": 30,
        "C": 90,
    }

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)

    def build_count_schedule(self, *, warehouse_id: int | None = None) -> list[dict[str, Any]]:
        """Return SKUs due or overdue for physical cycle counting."""
        abc_result = ABCXYZAnalyzer(self.db).analyze(lookback_days=90)
        abc_by_prod = {item["product_id"]: item for item in abc_result.get("items", [])}
        now = datetime.now(UTC)

        schedule: list[dict[str, Any]] = []
        for prod in self.product_repo.list_all():
            abc_info = abc_by_prod.get(prod.id, {})
            abc_class = abc_info.get("abc_class", "C")
            interval_days = self.FREQUENCY_DAYS.get(abc_class, 90)

            inv_list = self.inv_repo.list_by_product(prod.id)
            if warehouse_id is not None:
                inv_list = [i for i in inv_list if i.warehouse_id == warehouse_id]

            for inv in inv_list:
                if inv.last_counted_at is None:
                    days_since = 999
                    due = True
                else:
                    lc = inv.last_counted_at
                    if lc.tzinfo is None:
                        lc = lc.replace(tzinfo=UTC)
                    days_since = max(0, (now - lc).days)
                    due = days_since >= interval_days

                if due:
                    schedule.append(
                        {
                            "product_id": prod.id,
                            "sku": prod.sku,
                            "product_name": prod.name,
                            "warehouse_id": inv.warehouse_id,
                            "abc_class": abc_class,
                            "target_interval_days": interval_days,
                            "days_since_last_count": days_since,
                            "system_quantity": inv.quantity_on_hand,
                            "priority": "high" if abc_class == "A" else ("medium" if abc_class == "B" else "low"),
                        }
                    )

        schedule.sort(
            key=lambda x: (
                0 if x["priority"] == "high" else 1 if x["priority"] == "medium" else 2,
                -x["days_since_last_count"],
            )
        )
        return schedule
