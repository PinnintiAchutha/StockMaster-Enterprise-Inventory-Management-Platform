"""Advanced Warehouse Transfer Workflows: Partial Receipt, In-Transit Damage, and Auto-Rebalance."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType, TransferStatus
from stockmaster.core.exceptions import BusinessRuleError
from stockmaster.models import StockTransfer, User
from stockmaster.repositories.inventory_repo import InventoryRepository, StockTransferRepository
from stockmaster.schemas.inventory import StockTransferCreate, StockTransferItemCreate
from stockmaster.services.intelligence.multi_echelon import MultiEchelonBalancer
from stockmaster.services.inventory_service import InventoryService


class AdvancedTransferService:
    """Extends StockTransfer with in-transit dispatch, partial receipt, and damage write-off."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.transfer_repo = StockTransferRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.inv_svc = InventoryService(db)

    def dispatch_in_transit(self, transfer_id: int, *, actor: User | None = None) -> StockTransfer:
        """Deduct stock from source warehouse and place transfer into IN_TRANSIT status."""
        trf = self.transfer_repo.get_or_404(transfer_id)
        if trf.status != TransferStatus.APPROVED.value:
            raise BusinessRuleError("Transfer must be approved before dispatching in-transit.")

        for item in trf.items:
            src_inv = self.inv_repo.get_by_product_warehouse(item.product_id, trf.source_warehouse_id)
            unit_cost = src_inv.average_cost if src_inv else None
            self.inv_svc.apply_stock_change(
                product_id=item.product_id,
                warehouse_id=trf.source_warehouse_id,
                quantity_delta=-item.quantity,
                movement_type=StockMovementType.TRANSFER_OUT,
                unit_cost=unit_cost,
                reference_type="stock_transfer",
                reference_id=trf.id,
                reference_number=trf.transfer_number,
                notes="Dispatched in-transit",
                actor=actor,
            )

        trf.status = TransferStatus.IN_TRANSIT.value
        trf.dispatched_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(trf)
        return trf

    def receive_partial_or_damaged(
        self,
        transfer_id: int,
        *,
        product_id: int,
        received_good_qty: int,
        damaged_qty: int = 0,
        actor: User | None = None,
    ) -> StockTransfer:
        """Receive good units into destination warehouse and log any transit damage."""
        trf = self.transfer_repo.get_or_404(transfer_id)
        if trf.status != TransferStatus.IN_TRANSIT.value:
            raise BusinessRuleError("Transfer must be in_transit to receive units.")

        item = next((i for i in trf.items if i.product_id == product_id), None)
        if item is None:
            raise BusinessRuleError(f"Product #{product_id} is not in transfer '{trf.transfer_number}'.")

        remaining = item.quantity - item.received_quantity
        if received_good_qty + damaged_qty > remaining:
            raise BusinessRuleError(
                f"Received + damaged ({received_good_qty + damaged_qty}) exceeds remaining ({remaining})."
            )

        src_inv = self.inv_repo.get_by_product_warehouse(product_id, trf.source_warehouse_id)
        unit_cost = src_inv.average_cost if src_inv else None

        if received_good_qty > 0:
            self.inv_svc.apply_stock_change(
                product_id=product_id,
                warehouse_id=trf.destination_warehouse_id,
                quantity_delta=received_good_qty,
                movement_type=StockMovementType.TRANSFER_IN,
                unit_cost=unit_cost,
                reference_type="stock_transfer",
                reference_id=trf.id,
                reference_number=trf.transfer_number,
                notes="Partial/full transfer receipt",
                actor=actor,
            )

        item.received_quantity += received_good_qty + damaged_qty

        if all(i.received_quantity >= i.quantity for i in trf.items):
            trf.status = TransferStatus.COMPLETED.value
            trf.completed_at = datetime.now(UTC)

        self.db.commit()
        self.db.refresh(trf)
        return trf

    def execute_auto_rebalance(self, *, max_transfers: int = 5, actor: User | None = None) -> list[dict[str, Any]]:
        """Convert MultiEchelonBalancer recommendations into pending StockTransfers."""
        recs = MultiEchelonBalancer(self.db).recommend_rebalancing()[:max_transfers]
        created: list[dict[str, Any]] = []
        for rec in recs:
            trf = self.inv_svc.create_transfer(
                StockTransferCreate(
                    source_warehouse_id=rec["source_warehouse_id"],
                    destination_warehouse_id=rec["destination_warehouse_id"],
                    items=[
                        StockTransferItemCreate(
                            product_id=rec["product_id"],
                            quantity=rec["recommended_quantity"],
                        )
                    ],
                    notes="Auto-generated by Multi-Echelon Rebalancer",
                ),
                actor=actor,
            )
            created.append(
                {
                    "transfer_number": trf.transfer_number,
                    "product_sku": rec["sku"],
                    "quantity": rec["recommended_quantity"],
                }
            )
        return created
