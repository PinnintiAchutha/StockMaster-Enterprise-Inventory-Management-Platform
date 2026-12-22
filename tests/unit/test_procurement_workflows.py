"""Unit tests for PurchaseApprovalService, SupplierLeadTimeService, and PurchasePlanningEngine."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import PurchaseOrderStatus
from stockmaster.db.seed import seed_sample_data
from stockmaster.models import Product, Supplier, User, Warehouse
from stockmaster.schemas.procurement_ext import (
    ApprovalPolicyCreate,
    LeadTimeLogCreate,
    PurchasePlanRequest,
)
from stockmaster.schemas.purchase import PurchaseItemCreate, PurchaseOrderCreate
from stockmaster.services.approval_workflow_service import PurchaseApprovalService
from stockmaster.services.lead_time_service import SupplierLeadTimeService
from stockmaster.services.purchase_planner import PurchasePlanningEngine
from stockmaster.services.purchase_service import PurchaseService


def test_approval_workflow_lead_time_and_planner(db_session: Session) -> None:
    """Verify PO approval policy matching, lead-time stats, and budget-constrained planning."""
    seed_sample_data(db_session)
    admin = db_session.query(User).filter_by(username="admin").one()
    sup = db_session.query(Supplier).first()
    wh = db_session.query(Warehouse).filter_by(code="WH-MAIN").one()
    prod = db_session.query(Product).first()
    assert sup is not None and prod is not None

    po = PurchaseService(db_session).create_purchase_order(
        PurchaseOrderCreate(
            supplier_id=sup.id,
            warehouse_id=wh.id,
            items=[PurchaseItemCreate(product_id=prod.id, quantity_ordered=10, unit_cost=Decimal("200.00"))],
        )
    )

    app_svc = PurchaseApprovalService(db_session)
    app_svc.create_policy(
        ApprovalPolicyCreate(
            name="Executive High Value",
            required_role="administrator",
            min_amount=Decimal("1000.00"),
            requires_dual_approval=False,
        )
    )
    req = app_svc.submit_for_approval(po.id, actor=admin)
    assert req.required_role == "administrator"
    reviewed = app_svc.review_request(req.id, approve=True, actor=admin, comments="Approved")
    assert reviewed.status == "approved"
    db_session.refresh(po)
    assert po.status == PurchaseOrderStatus.APPROVED.value

    lt_svc = SupplierLeadTimeService(db_session)
    lt_svc.record_lead_time(LeadTimeLogCreate(supplier_id=sup.id, expected_days=5, actual_days=5))
    lt_svc.record_lead_time(LeadTimeLogCreate(supplier_id=sup.id, expected_days=5, actual_days=7))
    stats = lt_svc.get_supplier_lead_time_stats(sup.id)
    assert stats["observations"] == 2
    assert stats["avg_actual_days"] == 6.0
    assert stats["on_time_pct"] == 50.0

    plan = PurchasePlanningEngine(db_session).generate_plan(
        PurchasePlanRequest(
            warehouse_id=wh.id,
            max_budget=Decimal("15000.00"),
            auto_draft_pos=True,
            default_supplier_id=sup.id,
        ),
        actor=admin,
    )
    assert plan["selected_count"] >= 1
    assert len(plan["created_purchase_orders"]) >= 1
