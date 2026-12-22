"""Advanced Inventory Valuation Engine: Cost Layers, Landed Cost, FIFO/LIFO/WAC, and GMROI."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import InsufficientStockError
from stockmaster.models import SalesItem
from stockmaster.models.valuation import InventoryCostLayer, ValuationSnapshot
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.valuation import CostLayerCreate


class AdvancedValuationEngine:
    """Tracks FIFO/LIFO cost layers, allocates landed costs, and computes GMROI."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.inv_repo = InventoryRepository(db)

    def add_cost_layer(self, payload: CostLayerCreate) -> InventoryCostLayer:
        """Create a new cost layer allocating total_landed_charges across quantity."""
        self.product_repo.get_or_404(payload.product_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)
        landed_per_unit = (
            payload.total_landed_charges / Decimal(payload.quantity)
            if payload.total_landed_charges > 0
            else Decimal("0.0000")
        )
        layer = InventoryCostLayer(
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            layer_date=payload.layer_date or date.today(),
            original_quantity=payload.quantity,
            remaining_quantity=payload.quantity,
            base_unit_cost=payload.base_unit_cost,
            landed_cost_per_unit=round(landed_per_unit, 4),
            reference_number=payload.reference_number,
        )
        self.db.add(layer)
        self.db.commit()
        self.db.refresh(layer)
        return layer

    def consume_layers(
        self,
        product_id: int,
        warehouse_id: int,
        quantity: int,
        *,
        method: str = "fifo",
    ) -> Decimal:
        """Consume cost layers using FIFO or LIFO and return total COGS."""
        order_col = (
            InventoryCostLayer.layer_date.asc()
            if method.lower() == "fifo"
            else InventoryCostLayer.layer_date.desc()
        )
        layers = list(
            self.db.execute(
                select(InventoryCostLayer)
                .where(
                    InventoryCostLayer.product_id == product_id,
                    InventoryCostLayer.warehouse_id == warehouse_id,
                    InventoryCostLayer.remaining_quantity > 0,
                )
                .order_by(order_col, InventoryCostLayer.id.asc())
            )
            .scalars()
            .all()
        )
        total_avail = sum(layer.remaining_quantity for layer in layers)
        if total_avail < quantity:
            raise InsufficientStockError(
                f"Insufficient cost layers for product #{product_id}. Available: {total_avail}, requested: {quantity}."
            )

        remaining = quantity
        cogs = Decimal("0.00")
        for layer in layers:
            if remaining <= 0:
                break
            take = min(remaining, layer.remaining_quantity)
            cogs += Decimal(take) * layer.effective_unit_cost
            layer.remaining_quantity -= take
            remaining -= take

        self.db.commit()
        return round(cogs, 2)

    def compute_product_valuation(self, product_id: int, warehouse_id: int | None = None) -> dict[str, Any]:
        """Compare FIFO, LIFO, and Weighted Average valuation and compute GMROI."""
        self.product_repo.get_or_404(product_id)
        stmt = select(InventoryCostLayer).where(
            InventoryCostLayer.product_id == product_id,
            InventoryCostLayer.remaining_quantity > 0,
        )
        if warehouse_id is not None:
            stmt = stmt.where(InventoryCostLayer.warehouse_id == warehouse_id)
        layers = list(self.db.execute(stmt).scalars().all())

        total_qty = sum(layer.remaining_quantity for layer in layers)
        fifo_val = sum((Decimal(layer.remaining_quantity) * layer.effective_unit_cost for layer in layers), Decimal("0.00"))
        lifo_val = fifo_val  # Same total remaining layers; divergence occurs upon consumption

        inv_items = self.inv_repo.list_by_product(product_id)
        if warehouse_id is not None:
            inv_items = [i for i in inv_items if i.warehouse_id == warehouse_id]
        wac_val = sum((i.stock_value for i in inv_items), Decimal("0.00"))
        if total_qty == 0 and inv_items:
            total_qty = sum(i.quantity_on_hand for i in inv_items)
            fifo_val = wac_val
            lifo_val = wac_val

        # GMROI = Gross Margin / Average Inventory Cost
        sales_items = list(
            self.db.execute(select(SalesItem).where(SalesItem.product_id == product_id)).scalars().all()
        )
        gross_margin = sum(
            (s.line_total - (Decimal(s.quantity_ordered) * s.cost_price_at_sale) for s in sales_items),
            Decimal("0.00"),
        )
        denom = wac_val if wac_val > Decimal("0") else (fifo_val if fifo_val > Decimal("0") else Decimal("1.00"))
        gmroi = round(gross_margin / denom, 4)

        return {
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "total_quantity": total_qty,
            "fifo_value": round(fifo_val, 2),
            "lifo_value": round(lifo_val, 2),
            "wac_value": round(wac_val, 2),
            "gmroi": gmroi,
        }

    def create_snapshot(self, product_id: int, warehouse_id: int | None = None) -> ValuationSnapshot:
        """Persist a point-in-time valuation snapshot."""
        metrics = self.compute_product_valuation(product_id, warehouse_id=warehouse_id)
        snap = ValuationSnapshot(
            snapshot_date=date.today(),
            product_id=product_id,
            warehouse_id=warehouse_id,
            total_quantity=metrics["total_quantity"],
            fifo_value=metrics["fifo_value"],
            lifo_value=metrics["lifo_value"],
            wac_value=metrics["wac_value"],
            gmroi=metrics["gmroi"],
        )
        self.db.add(snap)
        self.db.commit()
        self.db.refresh(snap)
        return snap
