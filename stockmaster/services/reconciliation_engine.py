"""Blind Cycle Count & Tolerance-Based Inventory Reconciliation Engine."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from stockmaster.models import User
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.schemas.inventory import StockReconciliationCreate
from stockmaster.services.inventory_service import InventoryService


class ReconciliationEngine:
    """Evaluates physical counts against variance tolerances and executes reconciliations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.inv_repo = InventoryRepository(db)
        self.inv_svc = InventoryService(db)

    def evaluate_blind_count(
        self,
        *,
        warehouse_id: int,
        product_id: int,
        counted_quantity: int,
        tolerance_percent: float = 2.0,
        auto_apply_within_tolerance: bool = True,
        actor: User | None = None,
    ) -> dict[str, Any]:
        """Compare blind count to system stock, classify variance, and optionally reconcile."""
        inv = self.inv_repo.get_or_create(product_id, warehouse_id)
        system_qty = inv.quantity_on_hand
        variance = counted_quantity - system_qty
        variance_pct = (
            (abs(variance) / system_qty) * 100.0
            if system_qty > 0
            else (0.0 if counted_quantity == 0 else 100.0)
        )
        within_tolerance = variance_pct <= tolerance_percent

        applied_number: str | None = None
        if variance == 0 or (within_tolerance and auto_apply_within_tolerance):
            recon = self.inv_svc.reconcile_stock(
                StockReconciliationCreate(
                    warehouse_id=warehouse_id,
                    product_id=product_id,
                    counted_quantity=counted_quantity,
                    notes=f"Blind count (variance {variance_pct:.2f}%)",
                ),
                actor=actor,
            )
            applied_number = recon.reconciliation_number
            status = "auto_reconciled"
        else:
            status = "requires_manager_approval"

        return {
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "system_quantity": system_qty,
            "counted_quantity": counted_quantity,
            "variance": variance,
            "variance_percent": round(variance_pct, 2),
            "within_tolerance": within_tolerance,
            "status": status,
            "reconciliation_number": applied_number,
        }
