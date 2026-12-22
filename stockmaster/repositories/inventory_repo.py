"""Inventory, StockMovement, Adjustment, Reconciliation, Transfer, and Batch repositories."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.models.batch import ProductBatch, SerialNumber
from stockmaster.models.inventory import (
    InventoryItem,
    StockAdjustment,
    StockMovement,
    StockReconciliation,
    StockTransfer,
)
from stockmaster.repositories.base import BaseRepository


class InventoryRepository(BaseRepository[InventoryItem]):
    """Data access for warehouse-level product inventory."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, InventoryItem)

    def get_by_product_warehouse(self, product_id: int, warehouse_id: int) -> InventoryItem | None:
        """Fetch inventory record for a product in a specific warehouse."""
        stmt = select(InventoryItem).where(
            InventoryItem.product_id == product_id,
            InventoryItem.warehouse_id == warehouse_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_or_create(self, product_id: int, warehouse_id: int) -> InventoryItem:
        """Fetch or initialize an inventory record for a product/warehouse pair."""
        item = self.get_by_product_warehouse(product_id, warehouse_id)
        if item is None:
            item = InventoryItem(product_id=product_id, warehouse_id=warehouse_id)
            self.db.add(item)
            self.db.flush()
        return item

    def list_by_product(self, product_id: int) -> list[InventoryItem]:
        """Return inventory across all warehouses for a product."""
        stmt = select(InventoryItem).where(InventoryItem.product_id == product_id)
        return list(self.db.execute(stmt).scalars().all())

    def list_by_warehouse(self, warehouse_id: int) -> list[InventoryItem]:
        """Return all inventory records in a warehouse."""
        stmt = select(InventoryItem).where(InventoryItem.warehouse_id == warehouse_id)
        return list(self.db.execute(stmt).scalars().all())

    def get_total_on_hand(self, product_id: int) -> int:
        """Sum quantity_on_hand across all warehouses for a product."""
        stmt = select(func.coalesce(func.sum(InventoryItem.quantity_on_hand), 0)).where(
            InventoryItem.product_id == product_id
        )
        return int(self.db.execute(stmt).scalar_one())


class StockMovementRepository(BaseRepository[StockMovement]):
    """Data access for immutable stock movement ledger."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, StockMovement)


class StockAdjustmentRepository(BaseRepository[StockAdjustment]):
    """Data access for stock adjustments."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, StockAdjustment)


class StockReconciliationRepository(BaseRepository[StockReconciliation]):
    """Data access for stock reconciliations."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, StockReconciliation)


class StockTransferRepository(BaseRepository[StockTransfer]):
    """Data access for inter-warehouse stock transfers."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, StockTransfer)

    def get_by_number(self, transfer_number: str) -> StockTransfer | None:
        """Find a transfer by transfer_number."""
        stmt = select(StockTransfer).where(StockTransfer.transfer_number == transfer_number)
        return self.db.execute(stmt).scalar_one_or_none()


class ProductBatchRepository(BaseRepository[ProductBatch]):
    """Data access for product batches and FIFO/expiry queries."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, ProductBatch)

    def list_active_fifo(self, product_id: int, warehouse_id: int) -> list[ProductBatch]:
        """Return active batches with remaining stock ordered by expiry/creation (FIFO)."""
        stmt = (
            select(ProductBatch)
            .where(
                ProductBatch.product_id == product_id,
                ProductBatch.warehouse_id == warehouse_id,
                ProductBatch.is_active.is_(True),
                ProductBatch.remaining_quantity > 0,
            )
            .order_by(ProductBatch.expiry_date.asc().nulls_last(), ProductBatch.created_at.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def list_expiring_within(self, days: int) -> list[ProductBatch]:
        """Return active batches expiring within the next N days."""
        cutoff = date.today() + timedelta(days=days)
        stmt = (
            select(ProductBatch)
            .where(
                ProductBatch.is_active.is_(True),
                ProductBatch.remaining_quantity > 0,
                ProductBatch.expiry_date.is_not(None),
                ProductBatch.expiry_date <= cutoff,
            )
            .order_by(ProductBatch.expiry_date.asc())
        )
        return list(self.db.execute(stmt).scalars().all())


class SerialNumberRepository(BaseRepository[SerialNumber]):
    """Data access for serialized inventory units."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, SerialNumber)

    def get_by_serial(self, serial_number: str) -> SerialNumber | None:
        """Find a serial number record."""
        stmt = select(SerialNumber).where(SerialNumber.serial_number == serial_number.strip())
        return self.db.execute(stmt).scalar_one_or_none()
