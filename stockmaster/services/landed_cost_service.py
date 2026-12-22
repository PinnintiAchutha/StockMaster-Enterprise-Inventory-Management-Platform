"""Landed Cost Allocation Service for Purchase Orders (Freight, Customs, Insurance)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.repositories.purchase_repo import PurchaseOrderRepository
from stockmaster.schemas.valuation import CostLayerCreate
from stockmaster.services.valuation_engine import AdvancedValuationEngine


class LandedCostService:
    """Allocates freight, customs, and insurance charges across PO items by value or quantity."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.po_repo = PurchaseOrderRepository(db)
        self.val_engine = AdvancedValuationEngine(db)

    def allocate_to_purchase_order(
        self,
        po_id: int,
        *,
        freight_cost: Decimal = Decimal("0.00"),
        customs_duty: Decimal = Decimal("0.00"),
        insurance_cost: Decimal = Decimal("0.00"),
        method: str = "by_value",
        create_cost_layers: bool = True,
    ) -> dict[str, Any]:
        """Distribute landed charges across PO line items and optionally record cost layers."""
        po = self.po_repo.get_or_404(po_id)
        if not po.items:
            raise BusinessRuleError("Purchase order has no line items.")

        total_landed = freight_cost + customs_duty + insurance_cost
        if total_landed < Decimal("0"):
            raise BusinessRuleError("Total landed charges cannot be negative.")

        total_qty = sum(i.quantity_ordered for i in po.items)
        total_val = sum((Decimal(i.quantity_ordered) * i.unit_cost for i in po.items), Decimal("0.00"))

        allocations: list[dict[str, Any]] = []
        for item in po.items:
            if method == "by_quantity":
                weight = Decimal(item.quantity_ordered) / Decimal(max(1, total_qty))
            else:
                line_val = Decimal(item.quantity_ordered) * item.unit_cost
                weight = line_val / total_val if total_val > 0 else Decimal("0")

            allocated_charge = round(total_landed * weight, 2)
            per_unit_landed = round(allocated_charge / Decimal(max(1, item.quantity_ordered)), 4)
            effective_unit_cost = round(item.unit_cost + per_unit_landed, 4)

            if create_cost_layers:
                self.val_engine.add_cost_layer(
                    CostLayerCreate(
                        product_id=item.product_id,
                        warehouse_id=po.warehouse_id,
                        quantity=item.quantity_ordered,
                        base_unit_cost=item.unit_cost,
                        total_landed_charges=allocated_charge,
                        reference_number=po.po_number,
                    )
                )

            allocations.append(
                {
                    "purchase_item_id": item.id,
                    "product_id": item.product_id,
                    "quantity": item.quantity_ordered,
                    "base_unit_cost": float(item.unit_cost),
                    "allocated_landed_total": float(allocated_charge),
                    "landed_per_unit": float(per_unit_landed),
                    "effective_unit_cost": float(effective_unit_cost),
                }
            )

        return {
            "po_number": po.po_number,
            "method": method,
            "total_landed_charges": float(round(total_landed, 2)),
            "allocations": allocations,
        }
