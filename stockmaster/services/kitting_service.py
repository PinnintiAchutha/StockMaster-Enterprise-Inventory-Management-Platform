"""Kitting/BOM Assembly & Warehouse Dock/Capacity Planning Services."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from stockmaster.core.validators import validate_code
from stockmaster.models import User
from stockmaster.models.kitting import DockAppointment, KitComponent, KitDefinition
from stockmaster.repositories.inventory_repo import InventoryRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository
from stockmaster.services.inventory_service import InventoryService


class KitComponentInput(BaseModel):
    """Component product and quantity per kit."""

    component_product_id: int
    quantity_required: int = Field(gt=0)


class KitCreate(BaseModel):
    """Payload to define a Bill of Materials kit."""

    kit_code: str = Field(min_length=2, max_length=40)
    finished_product_id: int
    name: str = Field(min_length=2, max_length=180)
    components: list[KitComponentInput] = Field(min_length=1)
    notes: str | None = None


class DockAppointmentCreate(BaseModel):
    """Payload to schedule a warehouse dock appointment."""

    warehouse_id: int
    dock_door: str = Field(min_length=1, max_length=32)
    appointment_type: str = Field(pattern="^(inbound|outbound)$")
    carrier: str | None = None
    reference_number: str | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    notes: str | None = None


class DockAppointmentResponse(BaseModel):
    """Dock appointment response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_number: str
    warehouse_id: int
    dock_door: str
    appointment_type: str
    carrier: str | None = None
    reference_number: str | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    status: str


class KittingService:
    """Assembles and disassembles BOM kits atomically updating component and finished stock."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.product_repo = ProductRepository(db)
        self.warehouse_repo = WarehouseRepository(db)
        self.inv_svc = InventoryService(db)
        self.inv_repo = InventoryRepository(db)

    def create_kit(self, payload: KitCreate) -> KitDefinition:
        """Create a Bill of Materials kit definition."""
        code = validate_code(payload.kit_code, "Kit Code")
        if self.db.execute(select(KitDefinition).where(KitDefinition.kit_code == code)).scalar_one_or_none():
            raise ConflictError(f"Kit code '{code}' already exists.")
        self.product_repo.get_or_404(payload.finished_product_id)

        kit = KitDefinition(
            kit_code=code,
            finished_product_id=payload.finished_product_id,
            name=payload.name.strip(),
            notes=payload.notes,
        )
        for comp in payload.components:
            if comp.component_product_id == payload.finished_product_id:
                raise BusinessRuleError("Finished product cannot be a component of itself.")
            self.product_repo.get_or_404(comp.component_product_id)
            kit.components.append(
                KitComponent(
                    component_product_id=comp.component_product_id,
                    quantity_required=comp.quantity_required,
                )
            )
        self.db.add(kit)
        self.db.commit()
        self.db.refresh(kit)
        return kit

    def assemble_kit(
        self,
        kit_id: int,
        warehouse_id: int,
        quantity: int,
        *,
        actor: User | None = None,
    ) -> dict[str, Any]:
        """Deduct component SKUs and add finished kit units in a warehouse."""
        kit = self.db.execute(select(KitDefinition).where(KitDefinition.id == kit_id)).scalar_one_or_none()
        if kit is None:
            raise NotFoundError(f"Kit #{kit_id} not found.")
        self.warehouse_repo.get_or_404(warehouse_id)

        total_unit_cost = Decimal("0.00")
        for comp in kit.components:
            needed = comp.quantity_required * quantity
            comp_inv = self.inv_repo.get_by_product_warehouse(comp.component_product_id, warehouse_id)
            unit_cost = comp_inv.average_cost if comp_inv else Decimal("0.00")
            total_unit_cost += Decimal(comp.quantity_required) * unit_cost

            self.inv_svc.apply_stock_change(
                product_id=comp.component_product_id,
                warehouse_id=warehouse_id,
                quantity_delta=-needed,
                movement_type=StockMovementType.ADJUSTMENT_REMOVE,
                reference_type="kit_assembly",
                reference_id=kit.id,
                reference_number=kit.kit_code,
                notes=f"Consumed for assembling {quantity}x {kit.kit_code}",
                actor=actor,
            )

        self.inv_svc.apply_stock_change(
            product_id=kit.finished_product_id,
            warehouse_id=warehouse_id,
            quantity_delta=quantity,
            movement_type=StockMovementType.ADJUSTMENT_ADD,
            unit_cost=total_unit_cost if total_unit_cost > 0 else None,
            reference_type="kit_assembly",
            reference_id=kit.id,
            reference_number=kit.kit_code,
            notes=f"Assembled {quantity}x {kit.kit_code}",
            actor=actor,
        )
        self.db.commit()
        return {
            "kit_code": kit.kit_code,
            "assembled_quantity": quantity,
            "unit_bom_cost": float(round(total_unit_cost, 2)),
        }


class DockCapacityService:
    """Schedules warehouse dock appointments preventing door time conflicts."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.warehouse_repo = WarehouseRepository(db)

    def schedule_appointment(
        self,
        payload: DockAppointmentCreate,
        *,
        actor: User | None = None,
    ) -> DockAppointment:
        """Schedule a dock door slot, rejecting overlapping bookings on the same door."""
        self.warehouse_repo.get_or_404(payload.warehouse_id)
        if payload.scheduled_end <= payload.scheduled_start:
            raise BusinessRuleError("scheduled_end must be after scheduled_start.")

        existing = list(
            self.db.execute(
                select(DockAppointment).where(
                    DockAppointment.warehouse_id == payload.warehouse_id,
                    DockAppointment.dock_door == payload.dock_door.strip().upper(),
                    DockAppointment.status != "cancelled",
                )
            )
            .scalars()
            .all()
        )
        for appt in existing:
            s1 = appt.scheduled_start if appt.scheduled_start.tzinfo else appt.scheduled_start.replace(tzinfo=UTC)
            e1 = appt.scheduled_end if appt.scheduled_end.tzinfo else appt.scheduled_end.replace(tzinfo=UTC)
            s2 = payload.scheduled_start if payload.scheduled_start.tzinfo else payload.scheduled_start.replace(tzinfo=UTC)
            e2 = payload.scheduled_end if payload.scheduled_end.tzinfo else payload.scheduled_end.replace(tzinfo=UTC)
            if s1 < e2 and s2 < e1:
                raise ConflictError(f"Dock door '{payload.dock_door}' has an overlapping appointment.")

        appt = DockAppointment(
            appointment_number=f"DCK-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
            warehouse_id=payload.warehouse_id,
            dock_door=payload.dock_door.strip().upper(),
            appointment_type=payload.appointment_type,
            carrier=payload.carrier,
            reference_number=payload.reference_number,
            scheduled_start=payload.scheduled_start,
            scheduled_end=payload.scheduled_end,
            created_by=actor.id if actor else None,
            notes=payload.notes,
        )
        self.db.add(appt)
        self.db.commit()
        self.db.refresh(appt)
        return appt
