"""Warehouse, Zone, and Bin repositories."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.models.warehouse import Warehouse, WarehouseBin, WarehouseZone
from stockmaster.repositories.base import BaseRepository


class WarehouseRepository(BaseRepository[Warehouse]):
    """Data access for warehouses."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Warehouse)

    def get_by_code(self, code: str) -> Warehouse | None:
        """Find a warehouse by unique code."""
        stmt = self._base_query().where(Warehouse.code == code.strip().upper())
        return self.db.execute(stmt).scalar_one_or_none()

    def get_default(self) -> Warehouse | None:
        """Return the default warehouse if configured."""
        stmt = self._base_query().where(Warehouse.is_default.is_(True))
        return self.db.execute(stmt).scalar_one_or_none()


class WarehouseZoneRepository(BaseRepository[WarehouseZone]):
    """Data access for warehouse zones."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, WarehouseZone)

    def list_by_warehouse(self, warehouse_id: int) -> list[WarehouseZone]:
        """List all zones belonging to a warehouse."""
        stmt = select(WarehouseZone).where(WarehouseZone.warehouse_id == warehouse_id)
        return list(self.db.execute(stmt).scalars().all())


class WarehouseBinRepository(BaseRepository[WarehouseBin]):
    """Data access for warehouse bins."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, WarehouseBin)

    def list_by_zone(self, zone_id: int) -> list[WarehouseBin]:
        """List all bins inside a warehouse zone."""
        stmt = select(WarehouseBin).where(WarehouseBin.zone_id == zone_id)
        return list(self.db.execute(stmt).scalars().all())
