"""Inventory engine: stock adjustments, reconciliations, transfers, batches, and FIFO/WAC valuation."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import (
    AuditAction,
    NotificationSeverity,
    NotificationType,
    StockMovementType,
    TransferStatus,
)
from stockmaster.core.exceptions import BusinessRuleError, ConflictError, InsufficientStockError
from stockmaster.models.audit import Notification
from stockmaster.models.batch import ProductBatch, SerialNumber
from stockmaster.models.inventory import (
    InventoryItem,
    StockAdjustment,
    StockMovement,
    StockReconciliation,
    StockTransfer,
    StockTransferItem,
)
from stockmaster.models.user import User
from stockmaster.repositories.inventory_repo import (
    InventoryRepository,
    ProductBatchRepository,
    SerialNumberRepository,
    StockAdjustmentRepository,
    StockMovementRepository,
    StockReconciliationRepository,
    StockTransferRepository,
)
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.inventory import (
    ProductBatchCreate,
    SerialNumberCreate,
    StockAdjustmentCreate,
    StockReconciliationCreate,
    StockTransferCreate,
)
from stockmaster.services.audit_service import AuditService


class InventoryService:
    """Core inventory operations with atomic ledger updates and valuation calculations."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.inv_repo = InventoryRepository(db)
        self.movement_repo = StockMovementRepository(db)
        self.adj_repo = StockAdjustmentRepository(db)
        self.recon_repo = StockReconciliationRepository(db)
        self.transfer_repo = StockTransferRepository(db)
        self.batch_repo = ProductBatchRepository(db)
        self.serial_repo = SerialNumberRepository(db)
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.audit = AuditService(db)

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def _check_and_notify_stock_level(self, product_id: int, warehouse_id: int, new_qty: int) -> None:
        """Create low-stock or out-of-stock notifications when thresholds are breached."""
        product = self.product_repo.get(product_id)
        if product is None:
            return
        if new_qty <= 0:
            self.db.add(
                Notification(
                    notification_type=NotificationType.OUT_OF_STOCK.value,
                    severity=NotificationSeverity.CRITICAL.value,
                    title=f"Out of Stock: {product.sku}",
                    message=f"{product.name} ({product.sku}) is out of stock in warehouse #{warehouse_id}.",
                    entity_type="product",
                    entity_id=product.id,
                )
            )
        elif new_qty <= product.min_stock:
            self.db.add(
                Notification(
                    notification_type=NotificationType.LOW_STOCK.value,
                    severity=NotificationSeverity.WARNING.value,
                    title=f"Low Stock Alert: {product.sku}",
                    message=(
                        f"{product.name} ({product.sku}) has {new_qty} units remaining "
                        f"(min threshold: {product.min_stock})."
                    ),
                    entity_type="product",
                    entity_id=product.id,
                )
            )
        elif new_qty > product.max_stock:
            self.db.add(
                Notification(
                    notification_type=NotificationType.OVERSTOCK.value,
                    severity=NotificationSeverity.INFO.value,
                    title=f"Overstock Alert: {product.sku}",
                    message=(
                        f"{product.name} ({product.sku}) has {new_qty} units "
                        f"(max threshold: {product.max_stock})."
                    ),
                    entity_type="product",
                    entity_id=product.id,
                )
            )

    def apply_stock_change(
        self,
        *,
        product_id: int,
        warehouse_id: int,
        quantity_delta: int,
        movement_type: StockMovementType,
        unit_cost: Decimal | None = None,
        batch_id: int | None = None,
        reference_type: str | None = None,
        reference_id: int | None = None,
        reference_number: str | None = None,
        notes: str | None = None,
        actor: User | None = None,
    ) -> InventoryItem:
        """Atomically update inventory quantity, weighted average cost, and movement ledger."""
        product = self.product_repo.get_or_404(product_id)
        self.warehouse_repo.get_or_404(warehouse_id)
        inv = self.inv_repo.get_or_create(product_id, warehouse_id)

        qty_before = inv.quantity_on_hand
        qty_after = qty_before + quantity_delta
        if qty_after < 0:
            raise InsufficientStockError(
                f"Insufficient stock for '{product.sku}' in warehouse #{warehouse_id}. "
                f"Available: {qty_before}, requested change: {quantity_delta}.",
                details={"product_id": product_id, "warehouse_id": warehouse_id, "available": qty_before},
            )

        effective_cost = unit_cost if unit_cost is not None else (inv.average_cost or product.purchase_price)

        if quantity_delta > 0 and effective_cost >= Decimal("0"):
            total_prev_val = Decimal(qty_before) * inv.average_cost
            total_added_val = Decimal(quantity_delta) * effective_cost
            if qty_after > 0:
                inv.average_cost = (total_prev_val + total_added_val) / Decimal(qty_after)
        elif inv.average_cost == Decimal("0"):
            inv.average_cost = product.purchase_price

        inv.quantity_on_hand = qty_after

        movement = StockMovement(
            product_id=product_id,
            warehouse_id=warehouse_id,
            batch_id=batch_id,
            movement_type=movement_type.value,
            quantity_change=quantity_delta,
            quantity_before=qty_before,
            quantity_after=qty_after,
            unit_cost=effective_cost,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_number=reference_number,
            notes=notes,
            performed_by=actor.id if actor else None,
        )
        self.db.add(movement)
        self._check_and_notify_stock_level(product_id, warehouse_id, qty_after)
        self.db.flush()
        return inv

    def adjust_stock(self, payload: StockAdjustmentCreate, *, actor: User | None = None) -> StockAdjustment:
        """Record an audited manual or cycle-count stock adjustment."""
        inv = self.inv_repo.get_or_create(payload.product_id, payload.warehouse_id)
        qty_before = inv.quantity_on_hand
        movement_type = (
            StockMovementType.DAMAGE_LOSS
            if payload.reason.value in {"damaged", "expired", "theft_loss"}
            else (
                StockMovementType.ADJUSTMENT_ADD
                if payload.quantity_delta > 0
                else StockMovementType.ADJUSTMENT_REMOVE
            )
        )
        adj_number = self._gen_number("ADJ")
        updated_inv = self.apply_stock_change(
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            quantity_delta=payload.quantity_delta,
            movement_type=movement_type,
            unit_cost=payload.unit_cost,
            reference_type="stock_adjustment",
            reference_number=adj_number,
            notes=payload.notes,
            actor=actor,
        )

        adjustment = StockAdjustment(
            adjustment_number=adj_number,
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            reason=payload.reason.value,
            quantity_before=qty_before,
            quantity_adjusted=payload.quantity_delta,
            quantity_after=updated_inv.quantity_on_hand,
            unit_cost=payload.unit_cost or updated_inv.average_cost,
            notes=payload.notes,
            created_by=actor.id if actor else None,
            approved_by=actor.id if actor else None,
        )
        self.adj_repo.create(adjustment)
        self.audit.log_action(
            action=AuditAction.CREATE.value,
            entity_type="stock_adjustment",
            entity_id=adjustment.id,
            user_id=actor.id if actor else None,
            username=actor.username if actor else None,
            new_values={"adjustment_number": adj_number, "delta": payload.quantity_delta},
        )
        self.db.commit()
        return adjustment

    def reconcile_stock(
        self,
        payload: StockReconciliationCreate,
        *,
        actor: User | None = None,
    ) -> StockReconciliation:
        """Reconcile physical count against system stock and log any discrepancy."""
        inv = self.inv_repo.get_or_create(payload.product_id, payload.warehouse_id)
        system_qty = inv.quantity_on_hand
        discrepancy = payload.counted_quantity - system_qty
        recon_num = self._gen_number("REC")

        if discrepancy != 0:
            self.apply_stock_change(
                product_id=payload.product_id,
                warehouse_id=payload.warehouse_id,
                quantity_delta=discrepancy,
                movement_type=StockMovementType.RECONCILIATION,
                reference_type="stock_reconciliation",
                reference_number=recon_num,
                notes=payload.notes,
                actor=actor,
            )

        inv.last_counted_at = datetime.now(UTC)
        discrepancy_value = Decimal(discrepancy) * inv.average_cost

        recon = StockReconciliation(
            reconciliation_number=recon_num,
            warehouse_id=payload.warehouse_id,
            product_id=payload.product_id,
            system_quantity=system_qty,
            counted_quantity=payload.counted_quantity,
            discrepancy=discrepancy,
            discrepancy_value=discrepancy_value,
            status="reconciled",
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        self.recon_repo.create(recon)
        self.db.commit()
        return recon

    def create_transfer(self, payload: StockTransferCreate, *, actor: User | None = None) -> StockTransfer:
        """Create a pending inter-warehouse stock transfer request."""
        if payload.source_warehouse_id == payload.destination_warehouse_id:
            raise BusinessRuleError("Source and destination warehouses must be different.")
        self.warehouse_repo.get_or_404(payload.source_warehouse_id)
        self.warehouse_repo.get_or_404(payload.destination_warehouse_id)

        for item in payload.items:
            inv = self.inv_repo.get_by_product_warehouse(item.product_id, payload.source_warehouse_id)
            available = inv.quantity_available if inv else 0
            if available < item.quantity:
                raise InsufficientStockError(
                    f"Insufficient available stock for product #{item.product_id} in source warehouse."
                )

        transfer = StockTransfer(
            transfer_number=self._gen_number("TRF"),
            source_warehouse_id=payload.source_warehouse_id,
            destination_warehouse_id=payload.destination_warehouse_id,
            status=TransferStatus.PENDING.value,
            requested_by=actor.id if actor else None,
            created_by=actor.id if actor else None,
            notes=payload.notes,
        )
        for item in payload.items:
            transfer.items.append(StockTransferItem(product_id=item.product_id, quantity=item.quantity))

        self.transfer_repo.create(transfer)
        self.db.commit()
        return transfer

    def approve_transfer(self, transfer_id: int, *, actor: User | None = None) -> StockTransfer:
        """Approve a pending stock transfer."""
        transfer = self.transfer_repo.get_or_404(transfer_id)
        if transfer.status != TransferStatus.PENDING.value:
            raise BusinessRuleError(f"Transfer '{transfer.transfer_number}' is not pending approval.")
        transfer.status = TransferStatus.APPROVED.value
        transfer.approved_by = actor.id if actor else None
        transfer.approved_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(transfer)
        return transfer

    def complete_transfer(self, transfer_id: int, *, actor: User | None = None) -> StockTransfer:
        """Execute an approved transfer, deducting from source and adding to destination."""
        transfer = self.transfer_repo.get_or_404(transfer_id)
        if transfer.status not in {TransferStatus.APPROVED.value, TransferStatus.IN_TRANSIT.value}:
            raise BusinessRuleError(
                f"Transfer '{transfer.transfer_number}' must be approved before completion."
            )

        for item in transfer.items:
            src_inv = self.inv_repo.get_by_product_warehouse(
                item.product_id, transfer.source_warehouse_id
            )
            unit_cost = src_inv.average_cost if src_inv else None

            self.apply_stock_change(
                product_id=item.product_id,
                warehouse_id=transfer.source_warehouse_id,
                quantity_delta=-item.quantity,
                movement_type=StockMovementType.TRANSFER_OUT,
                unit_cost=unit_cost,
                reference_type="stock_transfer",
                reference_id=transfer.id,
                reference_number=transfer.transfer_number,
                actor=actor,
            )
            self.apply_stock_change(
                product_id=item.product_id,
                warehouse_id=transfer.destination_warehouse_id,
                quantity_delta=item.quantity,
                movement_type=StockMovementType.TRANSFER_IN,
                unit_cost=unit_cost,
                reference_type="stock_transfer",
                reference_id=transfer.id,
                reference_number=transfer.transfer_number,
                actor=actor,
            )
            item.received_quantity = item.quantity

        now = datetime.now(UTC)
        transfer.dispatched_at = transfer.dispatched_at or now
        transfer.completed_at = now
        transfer.status = TransferStatus.COMPLETED.value
        self.db.commit()
        self.db.refresh(transfer)
        return transfer

    def reject_transfer(self, transfer_id: int, *, actor: User | None = None) -> StockTransfer:
        """Reject a pending stock transfer."""
        transfer = self.transfer_repo.get_or_404(transfer_id)
        if transfer.status != TransferStatus.PENDING.value:
            raise BusinessRuleError("Only pending transfers can be rejected.")
        transfer.status = TransferStatus.REJECTED.value
        transfer.approved_by = actor.id if actor else None
        self.db.commit()
        self.db.refresh(transfer)
        return transfer

    def create_batch(self, payload: ProductBatchCreate, *, actor: User | None = None) -> ProductBatch:
        """Register a new product batch/lot and optionally add its stock."""
        self.product_repo.get_or_404(payload.product_id)
        self.warehouse_repo.get_or_404(payload.warehouse_id)

        batch = ProductBatch(
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            batch_number=payload.batch_number.strip(),
            manufacturing_date=payload.manufacturing_date,
            expiry_date=payload.expiry_date,
            initial_quantity=payload.initial_quantity,
            remaining_quantity=payload.initial_quantity,
            unit_cost=payload.unit_cost,
            notes=payload.notes,
        )
        self.batch_repo.create(batch)
        self.apply_stock_change(
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            quantity_delta=payload.initial_quantity,
            movement_type=StockMovementType.INITIAL_STOCK,
            unit_cost=payload.unit_cost,
            batch_id=batch.id,
            reference_type="product_batch",
            reference_id=batch.id,
            reference_number=batch.batch_number,
            actor=actor,
        )
        self.db.commit()
        return batch

    def register_serial(self, payload: SerialNumberCreate) -> SerialNumber:
        """Register a serialized inventory item."""
        self.product_repo.get_or_404(payload.product_id)
        if self.serial_repo.get_by_serial(payload.serial_number) is not None:
            raise ConflictError(f"Serial number '{payload.serial_number}' already exists.")
        serial = SerialNumber(
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            batch_id=payload.batch_id,
            serial_number=payload.serial_number.strip(),
            warranty_expiry=payload.warranty_expiry,
            notes=payload.notes,
        )
        created = self.serial_repo.create(serial)
        self.db.commit()
        return created

    def calculate_fifo_valuation(self, product_id: int) -> Decimal:
        """Calculate total FIFO inventory value across all warehouses for a product."""
        inv_items = self.inv_repo.list_by_product(product_id)
        total_value = Decimal("0.00")
        for inv in inv_items:
            if inv.quantity_on_hand <= 0:
                continue
            batches = self.batch_repo.list_active_fifo(product_id, inv.warehouse_id)
            if not batches:
                total_value += Decimal(inv.quantity_on_hand) * inv.average_cost
                continue
            remaining_to_value = inv.quantity_on_hand
            for batch in batches:
                if remaining_to_value <= 0:
                    break
                take = min(remaining_to_value, batch.remaining_quantity)
                total_value += Decimal(take) * batch.unit_cost
                remaining_to_value -= take
            if remaining_to_value > 0:
                total_value += Decimal(remaining_to_value) * inv.average_cost
        return round(total_value, 2)
