"""Multi-tier Purchase Order Approval Workflow Service."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import PurchaseOrderStatus, RoleName
from stockmaster.core.exceptions import (
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
)
from stockmaster.models import User
from stockmaster.models.procurement_ext import PurchaseApprovalPolicy, PurchaseApprovalRequest
from stockmaster.repositories.purchase_repo import PurchaseOrderRepository
from stockmaster.schemas.procurement_ext import ApprovalPolicyCreate


class PurchaseApprovalService:
    """Evaluates PO amounts against approval policies and manages sign-off workflows."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.po_repo = PurchaseOrderRepository(db)

    def create_policy(self, payload: ApprovalPolicyCreate) -> PurchaseApprovalPolicy:
        """Create a new purchase approval threshold policy."""
        existing = self.db.execute(
            select(PurchaseApprovalPolicy).where(PurchaseApprovalPolicy.name == payload.name.strip())
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError(f"Policy '{payload.name}' already exists.")
        policy = PurchaseApprovalPolicy(
            name=payload.name.strip(),
            required_role=payload.required_role.strip().lower(),
            min_amount=payload.min_amount,
            max_amount=payload.max_amount,
            requires_dual_approval=payload.requires_dual_approval,
        )
        self.db.add(policy)
        self.db.commit()
        self.db.refresh(policy)
        return policy

    def submit_for_approval(self, po_id: int, *, actor: User | None = None) -> PurchaseApprovalRequest:
        """Match a PO to the applicable approval policy and create a pending approval request."""
        po = self.po_repo.get_or_404(po_id)
        policies = list(
            self.db.execute(
                select(PurchaseApprovalPolicy)
                .where(PurchaseApprovalPolicy.is_active.is_(True))
                .order_by(PurchaseApprovalPolicy.min_amount.desc())
            )
            .scalars()
            .all()
        )
        matched_policy: PurchaseApprovalPolicy | None = None
        for pol in policies:
            if po.total_amount >= pol.min_amount and (
                pol.max_amount is None or po.total_amount <= pol.max_amount
            ):
                matched_policy = pol
                break

        required_role = (
            matched_policy.required_role
            if matched_policy
            else RoleName.PURCHASE_MANAGER.value
        )
        req = PurchaseApprovalRequest(
            purchase_order_id=po.id,
            policy_id=matched_policy.id if matched_policy else None,
            required_role=required_role,
            status="pending",
            requested_by=actor.id if actor else None,
        )
        self.db.add(req)
        self.db.commit()
        self.db.refresh(req)
        return req

    def review_request(
        self,
        request_id: int,
        *,
        approve: bool,
        actor: User,
        comments: str | None = None,
    ) -> PurchaseApprovalRequest:
        """Approve or reject a pending PO approval request enforcing role authority."""
        req = self.db.execute(
            select(PurchaseApprovalRequest).where(PurchaseApprovalRequest.id == request_id)
        ).scalar_one_or_none()
        if req is None:
            raise NotFoundError(f"Approval request #{request_id} not found.")
        if req.status != "pending":
            raise BusinessRuleError("Approval request has already been reviewed.")

        actor_role = actor.role.name if actor.role else ""
        if not actor.is_superuser and actor_role not in {req.required_role, RoleName.SUPER_ADMIN.value, RoleName.ADMINISTRATOR.value}:
            raise AuthorizationError(
                f"Role '{req.required_role}' is required to review this purchase order."
            )

        req.status = "approved" if approve else "rejected"
        req.reviewed_by = actor.id
        req.comments = comments
        req.reviewed_at = datetime.now(UTC)

        po = self.po_repo.get_or_404(req.purchase_order_id)
        if approve:
            po.status = PurchaseOrderStatus.APPROVED.value
            po.approved_by = actor.id
            po.approved_at = req.reviewed_at
        else:
            po.status = PurchaseOrderStatus.CANCELLED.value

        self.db.commit()
        self.db.refresh(req)
        return req
