"""API endpoints for Dashboard Customization, Consignment, Drop-Shipping, and DB Diagnostics."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import get_current_user, require_permission
from stockmaster.db.session import get_db
from stockmaster.models.enterprise_ext import ConsignmentStock, DropShipOrder
from stockmaster.models.user import User
from stockmaster.services.enterprise_ext_service import (
    ConsignmentCreate,
    ConsignmentDropShipService,
    ConsignmentResponse,
    DashboardCustomizationService,
    DatabaseDiagnosticsService,
    DropShipCreate,
    DropShipResponse,
    SavedFilterCreate,
    SavedFilterResponse,
    WidgetConfigCreate,
    WidgetConfigResponse,
)

router = APIRouter(prefix="/enterprise", tags=["Dashboard Customization, Consignment & DB Ops"])


@router.get("/dashboard/widgets", response_model=list[WidgetConfigResponse])
def list_my_widgets(
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WidgetConfigResponse]:
    """List current user's customized dashboard widgets."""
    return [
        WidgetConfigResponse.model_validate(w)
        for w in DashboardCustomizationService(db).list_widgets(actor.id)
    ]


@router.post("/dashboard/widgets", response_model=WidgetConfigResponse, status_code=201)
def save_my_widget(
    payload: WidgetConfigCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WidgetConfigResponse:
    """Save or update a dashboard widget configuration."""
    return WidgetConfigResponse.model_validate(
        DashboardCustomizationService(db).upsert_widget(actor.id, payload)
    )


@router.get("/filters", response_model=list[SavedFilterResponse])
def list_saved_filters(
    module: str | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SavedFilterResponse]:
    """List saved filter views for the current user."""
    return [
        SavedFilterResponse.model_validate(f)
        for f in DashboardCustomizationService(db).list_filters(actor.id, module=module)
    ]


@router.post("/filters", response_model=SavedFilterResponse, status_code=201)
def save_filter_view(
    payload: SavedFilterCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedFilterResponse:
    """Save a reusable filter view."""
    return SavedFilterResponse.model_validate(
        DashboardCustomizationService(db).save_filter(actor.id, payload)
    )


@router.get("/consignment", response_model=list[ConsignmentResponse])
def list_consignments(
    _actor: User = Depends(require_permission("inventory:read")),
    db: Session = Depends(get_db),
) -> list[ConsignmentResponse]:
    """List supplier consignment stock records."""
    return [
        ConsignmentResponse.model_validate(c)
        for c in db.execute(select(ConsignmentStock)).scalars().all()
    ]


@router.post("/consignment", response_model=ConsignmentResponse, status_code=201)
def receive_consignment(
    payload: ConsignmentCreate,
    actor: User = Depends(require_permission("purchases:receive")),
    db: Session = Depends(get_db),
) -> ConsignmentResponse:
    """Receive supplier-owned consignment inventory."""
    return ConsignmentResponse.model_validate(
        ConsignmentDropShipService(db).receive_consignment(payload, actor=actor)
    )


@router.post("/consignment/{consignment_id}/consume")
def consume_consignment(
    consignment_id: int,
    quantity: int = Query(..., gt=0),
    _actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Consume consignment stock and calculate payable amount."""
    return ConsignmentDropShipService(db).consume_consignment(consignment_id, quantity)


@router.get("/dropship", response_model=list[DropShipResponse])
def list_dropship_orders(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[DropShipResponse]:
    """List drop-ship orders."""
    return [
        DropShipResponse.model_validate(d)
        for d in db.execute(select(DropShipOrder)).scalars().all()
    ]


@router.post("/dropship", response_model=DropShipResponse, status_code=201)
def create_dropship_order(
    payload: DropShipCreate,
    actor: User = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> DropShipResponse:
    """Create a supplier-to-customer drop-ship order."""
    return DropShipResponse.model_validate(
        ConsignmentDropShipService(db).create_dropship(payload, actor=actor)
    )


@router.post("/dropship/{dropship_id}/ship", response_model=DropShipResponse)
def ship_dropship_order(
    dropship_id: int,
    tracking_number: str = Query(...),
    _actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> DropShipResponse:
    """Mark a drop-ship order as shipped."""
    return DropShipResponse.model_validate(
        ConsignmentDropShipService(db).mark_dropship_shipped(dropship_id, tracking_number)
    )


@router.get("/db/table-stats")
def get_db_table_stats(
    _actor: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return row and index counts for all database tables."""
    return DatabaseDiagnosticsService(db).get_table_stats()


@router.post("/db/analyze")
def run_db_analyze(
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Run SQLite ANALYZE to optimize query planner statistics."""
    return DatabaseDiagnosticsService(db).run_analyze()
