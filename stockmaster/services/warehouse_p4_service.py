"""Enterprise Warehouse Hierarchy, Packing Slip, and Audit Session Services."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models import User, WarehouseBin, WarehouseZone
from stockmaster.models.fulfillment import BinInventory
from stockmaster.models.warehouse_p4 import (
    PackingSlip,
    WarehouseAuditItem,
    WarehouseAuditSession,
)
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.sales_repo import SalesOrderRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.schemas.inventory import StockReconciliationCreate
from stockmaster.services.inventory_service import InventoryService


class AuditCountInput(BaseModel):
    """Counted quantity for a product in an audit session."""

    product_id: int
    counted_quantity: int = Field(ge=0)


class AuditSessionCreate(BaseModel):
    """Payload to start a warehouse audit session."""

    warehouse_id: int
    audit_type: str = Field(default="cycle_count", pattern="^(cycle_count|full_physical|spot_check)$")
    notes: str | None = None


class PackingSlipCreate(BaseModel):
    """Payload to generate a packing slip for a sales order."""

    sales_order_id: int
    carton_count: int = Field(default=1, ge=1)
    total_weight_kg: Decimal = Field(default=Decimal("1.00"), ge=Decimal("0"))
    carrier: str | None = None
    tracking_number: str | None = None
    notes: str | None = None


class PackingSlipResponse(BaseModel):
    """Packing slip API response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slip_number: str
    sales_order_id: int
    warehouse_id: int
    carton_count: int
    total_weight_kg: Decimal
    carrier: str | None = None
    tracking_number: str | None = None
    status: str


class WarehouseHierarchyService:
    """Provides full Warehouse -> Zone -> Bin hierarchy and utilization mapping."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.wh_repo = WarehouseRepository(db)

    def get_location_tree(self, warehouse_id: int) -> dict[str, Any]:
        """Return nested Zone -> Bin -> Stock occupancy tree for a warehouse."""
        wh = self.wh_repo.get_or_404(warehouse_id)
        zones = list(
            self.db.execute(
                select(WarehouseZone).where(WarehouseZone.warehouse_id == warehouse_id)
            )
            .scalars()
            .all()
        )
        zone_nodes: list[dict[str, Any]] = []
        for z in zones:
            bins = list(
                self.db.execute(select(WarehouseBin).where(WarehouseBin.zone_id == z.id))
                .scalars()
                .all()
            )
            bin_nodes: list[dict[str, Any]] = []
            for b in bins:
                occupied = sum(
                    bi.quantity
                    for bi in self.db.execute(select(BinInventory).where(BinInventory.bin_id == b.id))
                    .scalars()
                    .all()
                )
                bin_nodes.append(
                    {
                        "bin_id": b.id,
                        "code": b.code,
                        "aisle": b.aisle,
                        "rack": b.rack,
                        "shelf": b.shelf,
                        "capacity_units": b.capacity_units,
                        "occupied_units": occupied,
                    }
                )
            zone_nodes.append(
                {
                    "zone_id": z.id,
                    "code": z.code,
                    "name": z.name,
                    "zone_type": z.zone_type,
                    "capacity_units": z.capacity_units,
                    "bins": bin_nodes,
                }
            )
        return {
            "warehouse_id": wh.id,
            "warehouse_code": wh.code,
            "warehouse_name": wh.name,
            "zones": zone_nodes,
        }


class PackingDispatchService:
    """Manages outbound packing slips and dispatch manifest confirmation."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.so_repo = SalesOrderRepository(db)

    def create_packing_slip(
        self,
        payload: PackingSlipCreate,
        *,
        actor: User | None = None,
    ) -> PackingSlip:
        """Create a packing slip for a sales order."""
        so = self.so_repo.get_or_404(payload.sales_order_id)
        slip = PackingSlip(
            slip_number=f"PCK-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
            sales_order_id=so.id,
            warehouse_id=so.warehouse_id,
            carton_count=payload.carton_count,
            total_weight_kg=payload.total_weight_kg,
            carrier=payload.carrier,
            tracking_number=payload.tracking_number,
            status="packed",
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        self.db.add(slip)
        self.db.commit()
        self.db.refresh(slip)
        return slip

    def mark_dispatched(self, slip_id: int, tracking_number: str) -> PackingSlip:
        """Mark packing slip as dispatched with final carrier tracking."""
        slip = self.db.execute(select(PackingSlip).where(PackingSlip.id == slip_id)).scalar_one_or_none()
        if slip is None:
            raise NotFoundError(f"Packing slip #{slip_id} not found.")
        slip.status = "dispatched"
        slip.tracking_number = tracking_number.strip()
        self.db.commit()
        self.db.refresh(slip)
        return slip


class WarehouseAuditService:
    """Manages physical warehouse audit sessions and posts approved variances."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.wh_repo = WarehouseRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.inv_svc = InventoryService(db)

    def start_audit(self, payload: AuditSessionCreate, *, actor: User | None = None) -> WarehouseAuditSession:
        """Open a new warehouse audit session."""
        self.wh_repo.get_or_404(payload.warehouse_id)
        sess = WarehouseAuditSession(
            audit_number=f"AUD-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
            warehouse_id=payload.warehouse_id,
            audit_type=payload.audit_type,
            status="in_progress",
            notes=payload.notes,
            created_by=actor.id if actor else None,
        )
        self.db.add(sess)
        self.db.commit()
        self.db.refresh(sess)
        return sess

    def record_counts_and_complete(
        self,
        audit_id: int,
        counts: list[AuditCountInput],
        *,
        post_reconciliations: bool = True,
        actor: User | None = None,
    ) -> dict[str, Any]:
        """Record counted quantities, compute variances, and optionally reconcile inventory."""
        sess = self.db.execute(
            select(WarehouseAuditSession).where(WarehouseAuditSession.id == audit_id)
        ).scalar_one_or_none()
        if sess is None:
            raise NotFoundError(f"Audit session #{audit_id} not found.")
        if sess.status != "in_progress":
            raise BusinessRuleError("Audit session is already completed.")

        total_abs_variance = 0
        for item_in in counts:
            inv = self.inv_repo.get_or_create(item_in.product_id, sess.warehouse_id)
            expected = inv.quantity_on_hand
            variance = item_in.counted_quantity - expected
            total_abs_variance += abs(variance)
            sess.items.append(
                WarehouseAuditItem(
                    product_id=item_in.product_id,
                    expected_quantity=expected,
                    counted_quantity=item_in.counted_quantity,
                    variance=variance,
                )
            )
            if post_reconciliations and variance != 0:
                self.inv_svc.reconcile_stock(
                    StockReconciliationCreate(
                        warehouse_id=sess.warehouse_id,
                        product_id=item_in.product_id,
                        counted_quantity=item_in.counted_quantity,
                        notes=f"Posted from audit {sess.audit_number}",
                    ),
                    actor=actor,
                )

        sess.status = "completed"
        sess.completed_at = datetime.now(UTC)
        self.db.commit()
        return {
            "audit_number": sess.audit_number,
            "items_audited": len(counts),
            "total_abs_variance": total_abs_variance,
            "status": sess.status,
        }
