"""Dashboard Customization, Consignment, Drop-Ship, and Database Diagnostics Services."""

from __future__ import annotations

import json
import secrets
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, InsufficientStockError, NotFoundError
from stockmaster.models import User
from stockmaster.models.enterprise_ext import (
    ConsignmentStock,
    DashboardWidgetConfig,
    DropShipOrder,
    SavedFilterView,
)
from stockmaster.repositories.partner_repo import SupplierRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.repositories.sales_repo import SalesOrderRepository
from stockmaster.repositories.warehouse_repo import WarehouseRepository


class WidgetConfigCreate(BaseModel):
    """Payload to save a dashboard widget configuration."""

    widget_key: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=120)
    position_order: int = Field(default=0, ge=0)
    is_visible: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class SavedFilterCreate(BaseModel):
    """Payload to save a reusable filter view."""

    module: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    filters: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class ConsignmentCreate(BaseModel):
    """Payload to register supplier consignment stock."""

    supplier_id: int
    product_id: int
    warehouse_id: int
    quantity_received: int = Field(gt=0)
    agreed_unit_cost: Decimal = Field(ge=Decimal("0"))


class DropShipCreate(BaseModel):
    """Payload to create a supplier-to-customer drop-ship order."""

    sales_order_id: int
    supplier_id: int
    product_id: int
    quantity: int = Field(gt=0)
    supplier_unit_cost: Decimal = Field(ge=Decimal("0"))
    expected_ship_date: date | None = None


class WidgetConfigResponse(BaseModel):
    """Widget configuration response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    widget_key: str
    title: str
    position_order: int
    is_visible: bool
    config_json: str | None = None


class SavedFilterResponse(BaseModel):
    """Saved filter view response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    module: str
    name: str
    filters_json: str
    is_default: bool


class ConsignmentResponse(BaseModel):
    """Consignment stock response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    consignment_number: str
    supplier_id: int
    product_id: int
    warehouse_id: int
    quantity_received: int
    quantity_consumed: int
    quantity_remaining: int
    agreed_unit_cost: Decimal
    status: str


class DropShipResponse(BaseModel):
    """Drop-ship order response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    dropship_number: str
    sales_order_id: int
    supplier_id: int
    product_id: int
    quantity: int
    supplier_unit_cost: Decimal
    status: str
    tracking_number: str | None = None


class DashboardCustomizationService:
    """Manages per-user dashboard widgets and saved filter views."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_widget(self, user_id: int, payload: WidgetConfigCreate) -> DashboardWidgetConfig:
        """Create or update a user's dashboard widget config."""
        widget = self.db.execute(
            select(DashboardWidgetConfig).where(
                DashboardWidgetConfig.user_id == user_id,
                DashboardWidgetConfig.widget_key == payload.widget_key,
            )
        ).scalar_one_or_none()
        if widget is None:
            widget = DashboardWidgetConfig(
                user_id=user_id,
                widget_key=payload.widget_key,
                title=payload.title,
                position_order=payload.position_order,
                is_visible=payload.is_visible,
                config_json=json.dumps(payload.config),
            )
            self.db.add(widget)
        else:
            widget.title = payload.title
            widget.position_order = payload.position_order
            widget.is_visible = payload.is_visible
            widget.config_json = json.dumps(payload.config)

        self.db.commit()
        self.db.refresh(widget)
        return widget

    def list_widgets(self, user_id: int) -> list[DashboardWidgetConfig]:
        """List dashboard widgets for a user ordered by position_order."""
        return list(
            self.db.execute(
                select(DashboardWidgetConfig)
                .where(DashboardWidgetConfig.user_id == user_id)
                .order_by(DashboardWidgetConfig.position_order.asc())
            )
            .scalars()
            .all()
        )

    def save_filter(self, user_id: int, payload: SavedFilterCreate) -> SavedFilterView:
        """Save a reusable filter view for a user."""
        view = SavedFilterView(
            user_id=user_id,
            module=payload.module.strip().lower(),
            name=payload.name.strip(),
            filters_json=json.dumps(payload.filters),
            is_default=payload.is_default,
        )
        self.db.add(view)
        self.db.commit()
        self.db.refresh(view)
        return view

    def list_filters(self, user_id: int, module: str | None = None) -> list[SavedFilterView]:
        """List saved filter views for a user."""
        stmt = select(SavedFilterView).where(SavedFilterView.user_id == user_id)
        if module:
            stmt = stmt.where(SavedFilterView.module == module.strip().lower())
        return list(self.db.execute(stmt).scalars().all())


class ConsignmentDropShipService:
    """Manages supplier consignment stock consumption and direct drop-ship orders."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.sup_repo = SupplierRepository(db)
        self.prod_repo = ProductRepository(db)
        self.wh_repo = WarehouseRepository(db)
        self.so_repo = SalesOrderRepository(db)

    def _gen_number(self, prefix: str) -> str:
        return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"

    def receive_consignment(self, payload: ConsignmentCreate, *, actor: User | None = None) -> ConsignmentStock:
        """Register supplier-owned consignment inventory."""
        self.sup_repo.get_or_404(payload.supplier_id)
        self.prod_repo.get_or_404(payload.product_id)
        self.wh_repo.get_or_404(payload.warehouse_id)

        rec = ConsignmentStock(
            consignment_number=self._gen_number("CSG"),
            supplier_id=payload.supplier_id,
            product_id=payload.product_id,
            warehouse_id=payload.warehouse_id,
            quantity_received=payload.quantity_received,
            agreed_unit_cost=payload.agreed_unit_cost,
            created_by=actor.id if actor else None,
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def consume_consignment(self, consignment_id: int, quantity: int) -> dict[str, Any]:
        """Consume consignment units and compute payable amount owed to supplier."""
        rec = self.db.execute(
            select(ConsignmentStock).where(ConsignmentStock.id == consignment_id)
        ).scalar_one_or_none()
        if rec is None:
            raise NotFoundError(f"Consignment #{consignment_id} not found.")
        if quantity > rec.quantity_remaining:
            raise InsufficientStockError("Requested quantity exceeds remaining consignment stock.")

        rec.quantity_consumed += quantity
        if rec.quantity_remaining == 0:
            rec.status = "depleted"
        self.db.commit()
        payable = round(Decimal(quantity) * rec.agreed_unit_cost, 2)
        return {
            "consignment_number": rec.consignment_number,
            "consumed_quantity": quantity,
            "remaining_quantity": rec.quantity_remaining,
            "payable_to_supplier": float(payable),
        }

    def create_dropship(self, payload: DropShipCreate, *, actor: User | None = None) -> DropShipOrder:
        """Create a direct supplier-to-customer drop-ship order."""
        self.so_repo.get_or_404(payload.sales_order_id)
        self.sup_repo.get_or_404(payload.supplier_id)
        self.prod_repo.get_or_404(payload.product_id)

        ds = DropShipOrder(
            dropship_number=self._gen_number("DRP"),
            sales_order_id=payload.sales_order_id,
            supplier_id=payload.supplier_id,
            product_id=payload.product_id,
            quantity=payload.quantity,
            supplier_unit_cost=payload.supplier_unit_cost,
            expected_ship_date=payload.expected_ship_date,
            created_by=actor.id if actor else None,
        )
        self.db.add(ds)
        self.db.commit()
        self.db.refresh(ds)
        return ds

    def mark_dropship_shipped(self, dropship_id: int, tracking_number: str) -> DropShipOrder:
        """Mark a drop-ship order as shipped with carrier tracking."""
        ds = self.db.execute(select(DropShipOrder).where(DropShipOrder.id == dropship_id)).scalar_one_or_none()
        if ds is None:
            raise NotFoundError(f"Drop-ship order #{dropship_id} not found.")
        if ds.status == "shipped":
            raise BusinessRuleError("Drop-ship order is already marked shipped.")
        ds.status = "shipped"
        ds.tracking_number = tracking_number.strip()
        self.db.commit()
        self.db.refresh(ds)
        return ds


class DatabaseDiagnosticsService:
    """Provides local database table statistics, index inspection, and SQLite ANALYZE."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_table_stats(self) -> list[dict[str, Any]]:
        """Return row counts and index counts for every table in the database."""
        bind = self.db.get_bind()
        insp = inspect(bind)
        stats: list[dict[str, Any]] = []
        for table_name in sorted(insp.get_table_names()):
            row_count = int(self.db.execute(text(f'SELECT COUNT(*) FROM "{table_name}"')).scalar_one())
            idx_count = len(insp.get_indexes(table_name))
            stats.append({"table": table_name, "rows": row_count, "indexes": idx_count})
        return stats

    def run_analyze(self) -> dict[str, str]:
        """Run SQLite ANALYZE to refresh query planner statistics."""
        self.db.execute(text("ANALYZE"))
        self.db.commit()
        return {"status": "analyzed"}
