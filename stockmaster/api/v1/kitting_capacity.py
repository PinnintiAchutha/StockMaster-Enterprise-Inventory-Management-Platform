"""API endpoints for Seasonal Analytics, Purchase Forecasting, Kitting/BOM, and Dock Scheduling."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.kitting import DockAppointment
from stockmaster.models.user import User
from stockmaster.services.intelligence.seasonal_analytics import SeasonalAnalyticsService
from stockmaster.services.kitting_service import (
    DockAppointmentCreate,
    DockAppointmentResponse,
    DockCapacityService,
    KitCreate,
    KittingService,
)

router = APIRouter(prefix="/operations", tags=["Seasonal Analytics, Kitting & Dock Scheduling"])


@router.get("/analytics/seasonality")
def get_sales_seasonality(
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return weekday and monthly sales seasonality indices."""
    return SeasonalAnalyticsService(db).get_sales_seasonality()


@router.get("/analytics/purchase-forecast")
def get_purchase_forecast(
    months_ahead: int = Query(6, ge=1, le=24),
    _actor: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Forecast monthly procurement spend locally."""
    return SeasonalAnalyticsService(db).forecast_purchase_spend(months_ahead=months_ahead)


@router.post("/kits", status_code=201)
def create_kit(
    payload: KitCreate,
    _actor: User = Depends(require_permission("products:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create a Bill of Materials kit definition."""
    kit = KittingService(db).create_kit(payload)
    return {"id": kit.id, "kit_code": kit.kit_code, "name": kit.name}


@router.post("/kits/{kit_id}/assemble")
def assemble_kit(
    kit_id: int,
    warehouse_id: int = Query(...),
    quantity: int = Query(..., gt=0),
    actor: User = Depends(require_permission("inventory:adjust")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Assemble finished kit units from component inventory."""
    return KittingService(db).assemble_kit(kit_id, warehouse_id, quantity, actor=actor)


@router.get("/docks", response_model=list[DockAppointmentResponse])
def list_dock_appointments(
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> list[DockAppointmentResponse]:
    """List scheduled warehouse dock appointments."""
    return [
        DockAppointmentResponse.model_validate(d)
        for d in db.execute(select(DockAppointment).order_by(DockAppointment.scheduled_start.asc())).scalars().all()
    ]


@router.post("/docks", response_model=DockAppointmentResponse, status_code=201)
def schedule_dock_appointment(
    payload: DockAppointmentCreate,
    actor: User = Depends(require_permission("warehouses:write")),
    db: Session = Depends(get_db),
) -> DockAppointmentResponse:
    """Schedule a warehouse dock appointment."""
    return DockAppointmentResponse.model_validate(
        DockCapacityService(db).schedule_appointment(payload, actor=actor)
    )
