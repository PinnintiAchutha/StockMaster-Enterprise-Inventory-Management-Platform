"""Automated Warehouse Putaway Rule Engine."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models import Product, WarehouseBin, WarehouseZone
from stockmaster.models.fulfillment import BinInventory
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository


class PutawayRuleEngine:
    """Recommends optimal storage zone & bin for incoming stock based on product attributes."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)

    def recommend_bin(
        self,
        *,
        warehouse_id: int,
        product_id: int,
        quantity: int,
    ) -> dict[str, Any]:
        """Select the best matching zone and bin with sufficient remaining capacity."""
        self.warehouse_repo.get_or_404(warehouse_id)
        product: Product = self.product_repo.get_or_404(product_id)

        preferred_zone_type = "cold" if product.is_perishable else ("picking" if quantity <= 50 else "bulk")

        zones = list(
            self.db.execute(
                select(WarehouseZone).where(
                    WarehouseZone.warehouse_id == warehouse_id,
                    WarehouseZone.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        # Rank zones: preferred_zone_type first, then standard, then others
        zones.sort(
            key=lambda z: (
                0 if z.zone_type == preferred_zone_type else (1 if z.zone_type == "standard" else 2)
            )
        )

        for zone in zones:
            bins = list(
                self.db.execute(
                    select(WarehouseBin).where(
                        WarehouseBin.zone_id == zone.id,
                        WarehouseBin.is_active.is_(True),
                    )
                )
                .scalars()
                .all()
            )
            for bin_obj in bins:
                occupied = sum(
                    b.quantity
                    for b in self.db.execute(
                        select(BinInventory).where(BinInventory.bin_id == bin_obj.id)
                    )
                    .scalars()
                    .all()
                )
                free_cap = bin_obj.capacity_units - occupied
                if free_cap >= quantity:
                    return {
                        "matched": True,
                        "warehouse_id": warehouse_id,
                        "product_id": product_id,
                        "preferred_zone_type": preferred_zone_type,
                        "recommended_zone_code": zone.code,
                        "recommended_bin_id": bin_obj.id,
                        "recommended_bin_code": bin_obj.code,
                        "available_capacity": free_cap,
                    }

        return {
            "matched": False,
            "warehouse_id": warehouse_id,
            "product_id": product_id,
            "preferred_zone_type": preferred_zone_type,
            "reason": "No bin with sufficient remaining capacity found.",
        }
