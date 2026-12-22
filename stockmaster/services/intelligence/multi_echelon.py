"""Multi-Echelon Warehouse Stock Balancing & Reallocation Engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository


@dataclass
class RebalanceRecommendation:
    """Recommended inter-warehouse stock transfer to eliminate shortages using surplus."""

    product_id: int
    sku: str
    product_name: str
    source_warehouse_id: int
    source_warehouse_name: str
    destination_warehouse_id: int
    destination_warehouse_name: str
    recommended_quantity: int
    source_surplus_before: int
    destination_deficit_before: int


class MultiEchelonBalancer:
    """Identifies surplus warehouses and deficit warehouses per SKU to recommend transfers."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.inv_repo = InventoryRepository(db)

    def recommend_rebalancing(self) -> list[dict[str, Any]]:
        """Compute optimal warehouse-to-warehouse transfer recommendations."""
        warehouses = {w.id: w for w in self.warehouse_repo.list_all()}
        if len(warehouses) < 2:
            return []

        recommendations: list[dict[str, Any]] = []
        for product in self.product_repo.list_all():
            surpluses: list[tuple[int, int]] = []
            deficits: list[tuple[int, int]] = []

            for wh_id in warehouses:
                inv = self.inv_repo.get_by_product_warehouse(product.id, wh_id)
                avail = inv.quantity_available if inv else 0
                if avail > product.reorder_level * 2:
                    surplus_qty = avail - product.reorder_level
                    surpluses.append((wh_id, surplus_qty))
                elif avail < product.min_stock:
                    deficit_qty = product.reorder_level - avail
                    deficits.append((wh_id, deficit_qty))

            surpluses.sort(key=lambda x: x[1], reverse=True)
            deficits.sort(key=lambda x: x[1], reverse=True)

            s_idx = 0
            d_idx = 0
            while s_idx < len(surpluses) and d_idx < len(deficits):
                s_wh_id, s_qty = surpluses[s_idx]
                d_wh_id, d_qty = deficits[d_idx]
                move_qty = min(s_qty, d_qty)
                if move_qty > 0:
                    recommendations.append(
                        {
                            "product_id": product.id,
                            "sku": product.sku,
                            "product_name": product.name,
                            "source_warehouse_id": s_wh_id,
                            "source_warehouse_name": warehouses[s_wh_id].name,
                            "destination_warehouse_id": d_wh_id,
                            "destination_warehouse_name": warehouses[d_wh_id].name,
                            "recommended_quantity": move_qty,
                            "source_surplus_before": s_qty,
                            "destination_deficit_before": d_qty,
                        }
                    )
                    surpluses[s_idx] = (s_wh_id, s_qty - move_qty)
                    deficits[d_idx] = (d_wh_id, d_qty - move_qty)
                if surpluses[s_idx][1] <= 0:
                    s_idx += 1
                if deficits[d_idx][1] <= 0:
                    d_idx += 1

        return recommendations
