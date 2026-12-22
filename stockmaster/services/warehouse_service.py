"""Warehouse, Zone, Bin, and Utilization analytics service."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, ConflictError
from stockmaster.core.validators import validate_code
from stockmaster.models.warehouse import Warehouse, WarehouseBin, WarehouseZone
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.user_repo import BranchRepository
from stockmaster.repositories.warehouse_repo import (
    WarehouseBinRepository,
    WarehouseRepository,
    WarehouseZoneRepository,
)
from stockmaster.schemas.warehouse import (
    WarehouseBinCreate,
    WarehouseCreate,
    WarehouseUpdate,
    WarehouseZoneCreate,
)


class WarehouseService:
    """Handles warehouse hierarchy, capacity tracking, and utilization metrics."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = WarehouseRepository(db)
        self.zone_repo = WarehouseZoneRepository(db)
        self.bin_repo = WarehouseBinRepository(db)
        self.branch_repo = BranchRepository(db)
        self.inv_repo = InventoryRepository(db)

    def create_warehouse(self, payload: WarehouseCreate) -> Warehouse:
        """Register a new warehouse."""
        code = validate_code(payload.code, "Warehouse Code")
        if self.repo.get_by_code(code) is not None:
            raise ConflictError(f"Warehouse code '{code}' already exists.")
        if payload.branch_id is not None:
            self.branch_repo.get_or_404(payload.branch_id)
        data = payload.model_dump()
        data["code"] = code
        wh = self.repo.create(Warehouse(**data))
        self.db.commit()
        return wh

    def update_warehouse(self, warehouse_id: int, payload: WarehouseUpdate) -> Warehouse:
        """Update warehouse details."""
        wh = self.repo.get_or_404(warehouse_id)
        updates = payload.model_dump(exclude_unset=True)
        if updates.get("branch_id") is not None:
            self.branch_repo.get_or_404(updates["branch_id"])
        updated = self.repo.update(wh, updates)
        self.db.commit()
        return updated

    def delete_warehouse(self, warehouse_id: int) -> None:
        """Soft-delete a warehouse if it has zero stock on hand."""
        wh = self.repo.get_or_404(warehouse_id)
        items = self.inv_repo.list_by_warehouse(warehouse_id)
        total_qty = sum(item.quantity_on_hand for item in items)
        if total_qty > 0:
            raise BusinessRuleError(
                f"Cannot delete warehouse '{wh.code}' while {total_qty} units are in stock."
            )
        self.repo.soft_delete(wh)
        self.db.commit()

    def create_zone(self, warehouse_id: int, payload: WarehouseZoneCreate) -> WarehouseZone:
        """Add a storage zone to a warehouse."""
        self.repo.get_or_404(warehouse_id)
        code = validate_code(payload.code, "Zone Code")
        zone = WarehouseZone(
            warehouse_id=warehouse_id,
            code=code,
            name=payload.name.strip(),
            zone_type=payload.zone_type,
            capacity_units=payload.capacity_units,
        )
        self.db.add(zone)
        self.db.commit()
        self.db.refresh(zone)
        return zone

    def create_bin(self, zone_id: int, payload: WarehouseBinCreate) -> WarehouseBin:
        """Add a storage bin inside a warehouse zone."""
        self.zone_repo.get_or_404(zone_id)
        code = validate_code(payload.code, "Bin Code")
        bin_obj = WarehouseBin(
            zone_id=zone_id,
            code=code,
            aisle=payload.aisle,
            rack=payload.rack,
            shelf=payload.shelf,
            capacity_units=payload.capacity_units,
        )
        self.db.add(bin_obj)
        self.db.commit()
        self.db.refresh(bin_obj)
        return bin_obj

    def get_utilization_report(self) -> list[dict[str, Any]]:
        """Compute capacity utilization and inventory value for every active warehouse."""
        warehouses = self.repo.list_all()
        results: list[dict[str, Any]] = []
        for wh in warehouses:
            items = self.inv_repo.list_by_warehouse(wh.id)
            total_units = sum(i.quantity_on_hand for i in items)
            total_value = sum((i.stock_value for i in items), Decimal("0.00"))
            cap = max(1, wh.total_capacity_units)
            util_pct = round((total_units / cap) * 100.0, 2)
            results.append(
                {
                    "warehouse_id": wh.id,
                    "warehouse_code": wh.code,
                    "warehouse_name": wh.name,
                    "capacity_units": wh.total_capacity_units,
                    "occupied_units": total_units,
                    "available_capacity": max(0, wh.total_capacity_units - total_units),
                    "utilization_percent": util_pct,
                    "sku_count": len([i for i in items if i.quantity_on_hand > 0]),
                    "inventory_value": float(round(total_value, 2)),
                }
            )
        return results
