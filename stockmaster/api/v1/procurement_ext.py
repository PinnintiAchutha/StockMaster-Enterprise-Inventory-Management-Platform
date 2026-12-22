"""Extended Procurement API: Approval Workflows, Supplier Lead-Time, and Purchase Planner."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.api.deps import require_permission
from stockmaster.db.session import get_db
from stockmaster.models.procurement_ext import PurchaseApprovalPolicy, PurchaseApprovalRequest
from stockmaster.models.user import User
from stockmaster.schemas.procurement_ext import (
    ApprovalPolicyCreate,
    ApprovalPolicyResponse,
    ApprovalRequestResponse,
    LeadTimeLogCreate,
    LeadTimeLogResponse,
    PurchasePlanRequest,
)
from stockmaster.services.approval_workflow_service import PurchaseApprovalService
from stockmaster.services.lead_time_service import SupplierLeadTimeService
from stockmaster.services.purchase_planner import PurchasePlanningEngine

router = APIRouter(prefix="/procurement", tags=["Procurement Workflows & Planning"])


@router.get("/policies", response_model=list[ApprovalPolicyResponse])
def list_approval_policies(
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> list[ApprovalPolicyResponse]:
    """List PO approval threshold policies."""
    return [
        ApprovalPolicyResponse.model_validate(p)
        for p in db.execute(select(PurchaseApprovalPolicy)).scalars().all()
    ]


@router.post("/policies", response_model=ApprovalPolicyResponse, status_code=201)
def create_approval_policy(
    payload: ApprovalPolicyCreate,
    _actor: User = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
) -> ApprovalPolicyResponse:
    """Create a PO approval threshold policy."""
    return ApprovalPolicyResponse.model_validate(PurchaseApprovalService(db).create_policy(payload))


@router.post("/orders/{po_id}/submit-approval", response_model=ApprovalRequestResponse, status_code=201)
def submit_po_for_approval(
    po_id: int,
    actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> ApprovalRequestResponse:
    """Submit a PO into the tiered approval workflow."""
    return ApprovalRequestResponse.model_validate(
        PurchaseApprovalService(db).submit_for_approval(po_id, actor=actor)
    )


@router.post("/approvals/{request_id}/review", response_model=ApprovalRequestResponse)
def review_po_approval(
    request_id: int,
    approve: bool,
    comments: str | None = None,
    actor: User = Depends(require_permission("purchases:approve")),
    db: Session = Depends(get_db),
) -> ApprovalRequestResponse:
    """Approve or reject a pending PO approval request."""
    return ApprovalRequestResponse.model_validate(
        PurchaseApprovalService(db).review_request(
            request_id, approve=approve, actor=actor, comments=comments
        )
    )


@router.get("/approvals", response_model=list[ApprovalRequestResponse])
def list_approval_requests(
    _actor: User = Depends(require_permission("purchases:read")),
    db: Session = Depends(get_db),
) -> list[ApprovalRequestResponse]:
    """List PO approval requests."""
    return [
        ApprovalRequestResponse.model_validate(r)
        for r in db.execute(select(PurchaseApprovalRequest).order_by(PurchaseApprovalRequest.id.desc())).scalars().all()
    ]


@router.post("/lead-times", response_model=LeadTimeLogResponse, status_code=201)
def record_lead_time(
    payload: LeadTimeLogCreate,
    _actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> LeadTimeLogResponse:
    """Record a supplier delivery lead-time observation."""
    return LeadTimeLogResponse.model_validate(SupplierLeadTimeService(db).record_lead_time(payload))


@router.get("/suppliers/{supplier_id}/lead-time-stats")
def get_supplier_lead_time_stats(
    supplier_id: int,
    _actor: User = Depends(require_permission("suppliers:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return average lead time, std deviation, and on-time percentage for a supplier."""
    return SupplierLeadTimeService(db).get_supplier_lead_time_stats(supplier_id)


@router.post("/plan")
def generate_purchase_plan(
    payload: PurchasePlanRequest,
    actor: User = Depends(require_permission("purchases:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate a budget-constrained replenishment plan and optional draft POs."""
    return PurchasePlanningEngine(db).generate_plan(payload, actor=actor)
