"""Sales Territory & Commission Calculation Service."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models.sales import SalesOrder
from stockmaster.models.sales_commission import (
    SalesCommissionLedger,
    SalesCommissionRule,
    SalesTerritory,
)
from stockmaster.schemas.enterprise_ops_p4 import (
    CommissionCalculateInput,
    CommissionRuleCreate,
    TerritoryCreate,
)


class SalesTerritoryCommissionService:
    """Manage sales territories, tiered commission rules, and rep commission payouts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_territory(self, payload: TerritoryCreate) -> SalesTerritory:
        """Create a new sales territory."""
        existing = self.db.scalar(select(SalesTerritory).where(SalesTerritory.code == payload.code))
        if existing:
            raise BusinessRuleError(f"Territory code '{payload.code}' already exists")
        territory = SalesTerritory(
            code=payload.code,
            name=payload.name,
            region=payload.region,
            country=payload.country,
            manager_name=payload.manager_name,
            target_revenue=payload.target_revenue,
        )
        self.db.add(territory)
        self.db.flush()
        return territory

    def create_commission_rule(self, payload: CommissionRuleCreate) -> SalesCommissionRule:
        """Create a tiered sales commission rule."""
        if payload.territory_id and not self.db.get(SalesTerritory, payload.territory_id):
            raise NotFoundError("Sales territory not found")
        existing = self.db.scalar(
            select(SalesCommissionRule).where(SalesCommissionRule.rule_code == payload.rule_code)
        )
        if existing:
            raise BusinessRuleError(f"Commission rule '{payload.rule_code}' already exists")

        rule = SalesCommissionRule(
            rule_code=payload.rule_code,
            territory_id=payload.territory_id,
            tier_min_revenue=payload.tier_min_revenue,
            commission_rate_pct=payload.commission_rate_pct,
            bonus_flat_amount=payload.bonus_flat_amount,
        )
        self.db.add(rule)
        self.db.flush()
        return rule

    def _select_best_rule(self, order_amount: Decimal, territory_id: int | None) -> SalesCommissionRule:
        """Select highest qualifying active commission rule for order amount and territory."""
        rules = list(
            self.db.scalars(
                select(SalesCommissionRule)
                .where(
                    SalesCommissionRule.is_active.is_(True),
                    SalesCommissionRule.tier_min_revenue <= order_amount,
                )
                .order_by(SalesCommissionRule.tier_min_revenue.desc())
            ).all()
        )
        if territory_id is not None:
            for r in rules:
                if r.territory_id == territory_id:
                    return r
        for r in rules:
            if r.territory_id is None:
                return r
        raise BusinessRuleError("No active commission rule matches the order amount")

    def accrue_commission(self, payload: CommissionCalculateInput) -> SalesCommissionLedger:
        """Calculate and accrue commission for a sales order."""
        order = self.db.get(SalesOrder, payload.sales_order_id)
        if not order:
            raise NotFoundError("Sales order not found")
        if payload.territory_id and not self.db.get(SalesTerritory, payload.territory_id):
            raise NotFoundError("Sales territory not found")

        existing = self.db.scalar(
            select(SalesCommissionLedger).where(
                SalesCommissionLedger.sales_order_id == payload.sales_order_id
            )
        )
        if existing:
            raise BusinessRuleError("Commission has already been accrued for this sales order")

        order_amount = Decimal(order.total_amount)
        rule = self._select_best_rule(order_amount, payload.territory_id)
        commission_amt = (
            order_amount * (rule.commission_rate_pct / Decimal("100")) + rule.bonus_flat_amount
        ).quantize(Decimal("0.01"))

        entry = SalesCommissionLedger(
            sales_order_id=order.id,
            territory_id=payload.territory_id,
            rep_username=payload.rep_username,
            order_amount=order_amount,
            commission_rate_pct=rule.commission_rate_pct,
            commission_amount=commission_amt,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def approve_commission(self, ledger_id: int) -> SalesCommissionLedger:
        """Approve an accrued commission ledger entry for payout."""
        entry = self.db.get(SalesCommissionLedger, ledger_id)
        if not entry:
            raise NotFoundError("Commission ledger entry not found")
        if entry.status != "accrued":
            raise BusinessRuleError(f"Cannot approve commission in status '{entry.status}'")
        entry.status = "approved"
        entry.approved_at = datetime.now(UTC)
        self.db.flush()
        return entry

    def rep_summary(self, rep_username: str) -> dict[str, str | int]:
        """Return total orders, accrued, and approved commission amounts for a rep."""
        entries = list(
            self.db.scalars(
                select(SalesCommissionLedger).where(SalesCommissionLedger.rep_username == rep_username)
            ).all()
        )
        total_sales = sum((e.order_amount for e in entries), Decimal("0.00"))
        total_comm = sum((e.commission_amount for e in entries), Decimal("0.00"))
        approved_comm = sum(
            (e.commission_amount for e in entries if e.status in {"approved", "paid"}),
            Decimal("0.00"),
        )
        return {
            "rep_username": rep_username,
            "order_count": len(entries),
            "total_sales_amount": str(total_sales.quantize(Decimal("0.01"))),
            "total_commission_amount": str(total_comm.quantize(Decimal("0.01"))),
            "approved_commission_amount": str(approved_comm.quantize(Decimal("0.01"))),
        }
