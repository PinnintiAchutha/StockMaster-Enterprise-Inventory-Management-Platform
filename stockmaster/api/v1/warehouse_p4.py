"""Phase 4 Enterprise Warehouse API: Location Hierarchy, Packing Slips & Warehouse Audits."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.user import User
from stockmaster.models.warehouse_p4 import PackingSlip
from stockmaster.services.warehouse_p4_service import (
    AuditCountInput,
    AuditSessionCreate,
    PackingDispatchService,
    PackingSlipCreate,
    PackingSlipResponse,
    WarehouseAuditService,
    WarehouseHierarchyService,
)

router = APIRouter(prefix="/warehouse-p4", tags=["Enterprise Warehouse Hierarchy, Packing & Audits"])


@router.get("/{warehouse_id}/location-tree")
def get_warehouse_location_tree(
    warehouse_id: int,
    _actor: User = Depends(require_permission("warehouses:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return nested Warehouse -> Zone -> Bin occupancy hierarchy."""
    return WarehouseHierarchyService(db).get_location_tree(warehouse_id)


@router.get("/packing-slips", response_model=list[PackingSlipResponse])
def list_packing_slips(
    _actor: User = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[PackingSlipResponse]:
    """List outbound packing slips."""
    return [
        PackingSlipResponse.model_validate(p)
        for p in db.execute(select(PackingSlip).order_by(PackingSlip.id.desc())).scalars().all()
    ]


@router.post("/packing-slips", response_model=PackingSlipResponse, status_code=201)
def create_packing_slip(
    payload: PackingSlipCreate,
    actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> PackingSlipResponse:
    """Create an outbound packing slip for a sales order."""
    return PackingSlipResponse.model_validate(
        PackingDispatchService(db).create_packing_slip(payload, actor=actor)
    )


@router.post("/packing-slips/{slip_id}/dispatch", response_model=PackingSlipResponse)
def dispatch_packing_slip(
    slip_id: int,
    tracking_number: str = Query(...),
    _actor: User = Depends(require_permission("sales:dispatch")),
    db: Session = Depends(get_db),
) -> PackingSlipResponse:
    """Confirm dispatch on a packing slip."""
    return PackingSlipResponse.model_validate(
        PackingDispatchService(db).mark_dispatched(slip_id, tracking_number)
    )


@router.post("/audits", status_code=201)
def start_warehouse_audit(
    payload: AuditSessionCreate,
    actor: User = Depends(require_permission("inventory:reconcile")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Start a physical warehouse audit session."""
    sess = WarehouseAuditService(db).start_audit(payload, actor=actor)
    return {"id": sess.id, "audit_number": sess.audit_number, "status": sess.status}


@router.post("/audits/{audit_id}/complete")
def complete_warehouse_audit(
    audit_id: int,
    counts: list[AuditCountInput],
    post_reconciliations: bool = True,
    actor: User = Depends(require_permission("inventory:reconcile")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Record counted quantities and complete a warehouse audit session."""
    return WarehouseAuditService(db).record_counts_and_complete(
        audit_id, counts, post_reconciliations=post_reconciliations, actor=actor
    )
