"""Multi-branch operations: Branch P&L, budget tracking, and cross-branch comparison."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.constants import PurchaseOrderStatus, SalesOrderStatus
from stockmaster.models import InventoryItem, PurchaseOrder, SalesOrder, User, Warehouse
from stockmaster.models.tenant import BranchBudget
from stockmaster.repositories.user_repo import BranchRepository
from stockmaster.schemas.tenant import BranchBudgetCreate, BranchPnLResponse


class BranchOperationsService:
    """Computes branch-level financial P&L and manages branch budgets."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.branch_repo = BranchRepository(db)

    def set_branch_budget(self, branch_id: int, payload: BranchBudgetCreate) -> BranchBudget:
        """Create or update a branch budget for a fiscal period."""
        self.branch_repo.get_or_404(branch_id)
        period = payload.fiscal_period.strip().upper()
        existing = self.db.execute(
            select(BranchBudget).where(
                BranchBudget.branch_id == branch_id,
                BranchBudget.fiscal_period == period,
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = BranchBudget(
                branch_id=branch_id,
                fiscal_period=period,
                allocated_budget=payload.allocated_budget,
                notes=payload.notes,
            )
            self.db.add(existing)
        else:
            existing.allocated_budget = payload.allocated_budget
            if payload.notes is not None:
                existing.notes = payload.notes

        self.db.commit()
        self.db.refresh(existing)
        return existing

    def list_branch_budgets(self, branch_id: int) -> list[BranchBudget]:
        """List all budgets for a branch."""
        self.branch_repo.get_or_404(branch_id)
        return list(
            self.db.execute(
                select(BranchBudget).where(BranchBudget.branch_id == branch_id)
            )
            .scalars()
            .all()
        )

    def record_branch_spend(self, branch_id: int, fiscal_period: str, amount: Decimal) -> BranchBudget | None:
        """Increment actual_spend on a branch budget if configured."""
        budget = self.db.execute(
            select(BranchBudget).where(
                BranchBudget.branch_id == branch_id,
                BranchBudget.fiscal_period == fiscal_period.strip().upper(),
            )
        ).scalar_one_or_none()
        if budget is None:
            return None
        budget.actual_spend += amount
        self.db.commit()
        self.db.refresh(budget)
        return budget

    def get_branch_pnl(self, branch_id: int) -> BranchPnLResponse:
        """Compute branch inventory value, purchase spend, sales revenue, and cash margin."""
        branch = self.branch_repo.get_or_404(branch_id)
        wh_ids = list(
            self.db.execute(
                select(Warehouse.id).where(
                    Warehouse.branch_id == branch_id,
                    Warehouse.is_deleted.is_(False),
                )
            )
            .scalars()
            .all()
        )
        user_count = int(
            self.db.execute(
                select(func.count())
                .select_from(User)
                .where(User.branch_id == branch_id, User.is_deleted.is_(False))
            ).scalar_one()
        )

        if not wh_ids:
            return BranchPnLResponse(
                branch_id=branch.id,
                branch_code=branch.code,
                branch_name=branch.name,
                warehouse_count=0,
                user_count=user_count,
                inventory_value=Decimal("0.00"),
                purchase_spend=Decimal("0.00"),
                sales_revenue=Decimal("0.00"),
                gross_cash_margin=Decimal("0.00"),
            )

        inv_items = list(
            self.db.execute(
                select(InventoryItem).where(InventoryItem.warehouse_id.in_(wh_ids))
            )
            .scalars()
            .all()
        )
        inv_value = round(sum((i.stock_value for i in inv_items), Decimal("0.00")), 2)

        po_spend = self.db.execute(
            select(func.coalesce(func.sum(PurchaseOrder.total_amount), 0)).where(
                PurchaseOrder.warehouse_id.in_(wh_ids),
                PurchaseOrder.is_deleted.is_(False),
                PurchaseOrder.status != PurchaseOrderStatus.CANCELLED.value,
            )
        ).scalar_one()
        so_rev = self.db.execute(
            select(func.coalesce(func.sum(SalesOrder.total_amount), 0)).where(
                SalesOrder.warehouse_id.in_(wh_ids),
                SalesOrder.is_deleted.is_(False),
                SalesOrder.status != SalesOrderStatus.CANCELLED.value,
            )
        ).scalar_one()

        po_dec = Decimal(str(round(float(po_spend), 2)))
        so_dec = Decimal(str(round(float(so_rev), 2)))
        return BranchPnLResponse(
            branch_id=branch.id,
            branch_code=branch.code,
            branch_name=branch.name,
            warehouse_count=len(wh_ids),
            user_count=user_count,
            inventory_value=inv_value,
            purchase_spend=po_dec,
            sales_revenue=so_dec,
            gross_cash_margin=round(so_dec - po_dec, 2),
        )

    def compare_all_branches(self) -> list[BranchPnLResponse]:
        """Return P&L comparison across all active branches."""
        return [self.get_branch_pnl(b.id) for b in self.branch_repo.list_all()]
