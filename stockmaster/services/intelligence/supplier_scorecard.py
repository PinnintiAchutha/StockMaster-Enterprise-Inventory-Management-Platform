"""Weighted Multi-Factor Supplier Scorecard Engine."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from stockmaster.core.constants import PurchaseOrderStatus, ReturnType
from stockmaster.models import PurchaseOrder, StockReturn, Supplier


class SupplierScorecardEngine:
    """Computes composite 0-100 supplier reliability scores from real PO and return data."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def generate_scorecards(self) -> list[dict[str, Any]]:
        """Score every active supplier on delivery timeliness, fulfillment, and return rate."""
        suppliers = list(
            self.db.execute(select(Supplier).where(Supplier.is_deleted.is_(False))).scalars().all()
        )
        pos = list(
            self.db.execute(
                select(PurchaseOrder).where(PurchaseOrder.is_deleted.is_(False))
            )
            .scalars()
            .all()
        )
        returns = list(
            self.db.execute(
                select(StockReturn).where(StockReturn.return_type == ReturnType.SUPPLIER_RETURN.value)
            )
            .scalars()
            .all()
        )

        pos_by_sup: dict[int, list[PurchaseOrder]] = defaultdict(list)
        po_to_sup: dict[int, int] = {}
        for po in pos:
            pos_by_sup[po.supplier_id].append(po)
            po_to_sup[po.id] = po.supplier_id

        returns_by_sup: dict[int, int] = defaultdict(int)
        for ret in returns:
            if ret.purchase_order_id and ret.purchase_order_id in po_to_sup:
                returns_by_sup[po_to_sup[ret.purchase_order_id]] += ret.quantity

        scorecards: list[dict[str, Any]] = []
        for sup in suppliers:
            sup_pos = pos_by_sup.get(sup.id, [])
            total_orders = len(sup_pos)
            received_pos = [p for p in sup_pos if p.status == PurchaseOrderStatus.RECEIVED.value]
            on_time = sum(
                1
                for p in received_pos
                if p.expected_delivery_date is None
                or (p.received_date is not None and p.received_date <= p.expected_delivery_date)
            )
            on_time_pct = (on_time / len(received_pos)) * 100.0 if received_pos else 100.0

            total_units_ordered = sum(
                sum(item.quantity_ordered for item in p.items) for p in sup_pos
            )
            total_units_received = sum(
                sum(item.quantity_received for item in p.items) for p in sup_pos
            )
            fill_rate_pct = (
                (total_units_received / total_units_ordered) * 100.0
                if total_units_ordered > 0
                else 100.0
            )
            returned_units = returns_by_sup.get(sup.id, 0)
            defect_rate_pct = (
                (returned_units / total_units_received) * 100.0
                if total_units_received > 0
                else 0.0
            )
            quality_score = max(0.0, 100.0 - defect_rate_pct * 5.0)
            rating_score = (float(sup.rating) / 5.0) * 100.0

            composite = round(
                on_time_pct * 0.40 + fill_rate_pct * 0.25 + quality_score * 0.20 + rating_score * 0.15,
                2,
            )
            tier = "Platinum" if composite >= 90 else ("Gold" if composite >= 75 else ("Silver" if composite >= 60 else "At Risk"))
            spend = sum((p.total_amount for p in sup_pos), Decimal("0.00"))

            scorecards.append(
                {
                    "supplier_id": sup.id,
                    "supplier_code": sup.code,
                    "supplier_name": sup.name,
                    "total_orders": total_orders,
                    "on_time_delivery_pct": round(on_time_pct, 2),
                    "fill_rate_pct": round(fill_rate_pct, 2),
                    "defect_rate_pct": round(defect_rate_pct, 2),
                    "composite_score": composite,
                    "tier": tier,
                    "total_spend": float(round(spend, 2)),
                }
            )

        scorecards.sort(key=lambda s: s["composite_score"], reverse=True)
        return scorecards
