"""Local Operational Alert Rule Engine and Warehouse Slotting & Pick-Path Optimizer."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.core.exceptions import BusinessRuleError, NotFoundError
from stockmaster.models.audit import Notification
from stockmaster.models.inventory import StockMovement
from stockmaster.models.product import Product
from stockmaster.models.sales_commission import AlertRuleDefinition
from stockmaster.models.warehouse import Warehouse, WarehouseBin, WarehouseZone
from stockmaster.schemas.enterprise_ops_p4 import (
    AlertEvaluationResult,
    AlertRuleCreate,
    PickPathPlan,
    PickPathStop,
    SlottingRecommendation,
)


class LocalAlertRuleEngine:
    """Evaluate threshold alert rules locally without external APIs or webhooks."""

    _OPERATORS = {
        "lt": lambda a, b: a < b,
        "lte": lambda a, b: a <= b,
        "gt": lambda a, b: a > b,
        "gte": lambda a, b: a >= b,
        "eq": lambda a, b: a == b,
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_rule(self, payload: AlertRuleCreate) -> AlertRuleDefinition:
        """Register a local operational alert rule."""
        existing = self.db.scalar(
            select(AlertRuleDefinition).where(AlertRuleDefinition.rule_code == payload.rule_code)
        )
        if existing:
            raise BusinessRuleError(f"Alert rule '{payload.rule_code}' already exists")
        rule = AlertRuleDefinition(
            rule_code=payload.rule_code,
            name=payload.name,
            metric_key=payload.metric_key,
            operator=payload.operator,
            threshold_value=payload.threshold_value,
            severity=payload.severity,
            description=payload.description,
        )
        self.db.add(rule)
        self.db.flush()
        return rule

    def evaluate_metrics(
        self, metrics: dict[str, float | Decimal], emit_notifications: bool = True
    ) -> list[AlertEvaluationResult]:
        """Evaluate all active rules against a metrics snapshot and optionally emit notifications."""
        rules = list(
            self.db.scalars(
                select(AlertRuleDefinition).where(AlertRuleDefinition.is_active.is_(True))
            ).all()
        )
        results: list[AlertEvaluationResult] = []
        now = datetime.now(UTC)

        for rule in rules:
            if rule.metric_key not in metrics:
                continue
            observed = float(metrics[rule.metric_key])
            threshold = float(rule.threshold_value)
            comparator = self._OPERATORS[rule.operator]
            triggered = comparator(observed, threshold)

            if triggered and emit_notifications:
                rule.last_triggered_at = now
                self.db.add(
                    Notification(
                        title=f"[{rule.severity.upper()}] {rule.name}",
                        message=(
                            f"Rule {rule.rule_code} triggered: {rule.metric_key}={observed} "
                            f"({rule.operator} {threshold})"
                        ),
                        severity=rule.severity,
                        notification_type="alert_rule",
                    )
                )

            results.append(
                AlertEvaluationResult(
                    rule_code=rule.rule_code,
                    name=rule.name,
                    metric_key=rule.metric_key,
                    observed_value=observed,
                    threshold_value=threshold,
                    operator=rule.operator,
                    severity=rule.severity,
                    triggered=triggered,
                )
            )

        if emit_notifications:
            self.db.flush()
        return results


class WarehouseSlottingOptimizer:
    """Optimize SKU-to-bin slotting by velocity and compute Manhattan pick paths."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def recommend_slotting(self, warehouse_id: int, lookback_days: int = 30) -> list[SlottingRecommendation]:
        """Classify products by outbound velocity and recommend warehouse bin slotting."""
        if not self.db.get(Warehouse, warehouse_id):
            raise NotFoundError("Warehouse not found")

        since = datetime.now(UTC) - timedelta(days=lookback_days)
        bins = list(
            self.db.scalars(
                select(WarehouseBin)
                .join(WarehouseZone, WarehouseBin.zone_id == WarehouseZone.id)
                .where(WarehouseZone.warehouse_id == warehouse_id, WarehouseBin.is_active.is_(True))
                .order_by(WarehouseBin.aisle.asc(), WarehouseBin.rack.asc(), WarehouseBin.shelf.asc())
            ).all()
        )
        zone_map = {
            z.id: z
            for z in self.db.scalars(
                select(WarehouseZone).where(WarehouseZone.warehouse_id == warehouse_id)
            ).all()
        }

        products = list(self.db.scalars(select(Product).where(Product.is_active.is_(True))).all())
        recommendations: list[SlottingRecommendation] = []

        for idx, prod in enumerate(products):
            outbound = int(
                self.db.scalar(
                    select(func.coalesce(func.sum(func.abs(StockMovement.quantity_change)), 0)).where(
                        StockMovement.product_id == prod.id,
                        StockMovement.warehouse_id == warehouse_id,
                        StockMovement.movement_type == StockMovementType.SALES_DISPATCH,
                        StockMovement.created_at >= since,
                    )
                )
                or 0
            )
            if outbound >= 50:
                v_class = "fast"
                zone_type = "picking"
                rationale = "High outbound velocity; slot in ergonomic golden-zone picking bin."
            elif outbound >= 10:
                v_class = "medium"
                zone_type = "standard"
                rationale = "Moderate velocity; slot in standard mid-aisle storage."
            else:
                v_class = "slow"
                zone_type = "bulk"
                rationale = "Low velocity; consolidate into upper/rear bulk reserve bin."

            matched_bin = None
            for b in bins:
                z = zone_map.get(b.zone_id)
                if z and z.zone_type == zone_type:
                    matched_bin = b.code
                    break
            if matched_bin is None and bins:
                matched_bin = bins[idx % len(bins)].code

            recommendations.append(
                SlottingRecommendation(
                    product_id=prod.id,
                    sku=prod.sku,
                    product_name=prod.name,
                    velocity_units_30d=outbound,
                    velocity_class=v_class,  # type: ignore[arg-type]
                    recommended_zone_type=zone_type,
                    recommended_bin_code=matched_bin,
                    rationale=rationale,
                )
            )
        return recommendations

    @staticmethod
    def _bin_coords(bin_obj: WarehouseBin) -> tuple[int, int, int]:
        """Convert aisle/rack/shelf strings to deterministic integer coordinates."""
        aisle_num = sum(ord(c) for c in (bin_obj.aisle or "A"))
        rack_num = int("".join(c for c in (bin_obj.rack or "1") if c.isdigit()) or 1)
        shelf_num = int("".join(c for c in (bin_obj.shelf or "1") if c.isdigit()) or 1)
        return aisle_num, rack_num, shelf_num

    def optimize_pick_path(self, warehouse_id: int, bin_codes: list[str]) -> PickPathPlan:
        """Compute a nearest-neighbor Manhattan-distance pick path across requested bins."""
        if not self.db.get(Warehouse, warehouse_id):
            raise NotFoundError("Warehouse not found")
        if not bin_codes:
            return PickPathPlan(warehouse_id=warehouse_id, total_stops=0, total_manhattan_distance=0, stops=[])

        bins = list(
            self.db.scalars(
                select(WarehouseBin)
                .join(WarehouseZone, WarehouseBin.zone_id == WarehouseZone.id)
                .where(WarehouseZone.warehouse_id == warehouse_id, WarehouseBin.code.in_(bin_codes))
            ).all()
        )
        if not bins:
            raise NotFoundError("No matching bins found in warehouse")

        remaining = list(bins)
        current_coords = (0, 0, 0)
        ordered_stops: list[PickPathStop] = []
        total_dist = 0
        seq = 1

        while remaining:
            best_idx = 0
            best_dist = 10**9
            for i, cand in enumerate(remaining):
                cx, cy, cz = self._bin_coords(cand)
                dist = abs(cx - current_coords[0]) + abs(cy - current_coords[1]) + abs(cz - current_coords[2])
                if dist < best_dist:
                    best_dist = dist
                    best_idx = i
            chosen = remaining.pop(best_idx)
            step_dist = 0 if seq == 1 else best_dist
            total_dist += step_dist
            current_coords = self._bin_coords(chosen)
            ordered_stops.append(
                PickPathStop(
                    sequence=seq,
                    bin_code=chosen.code,
                    aisle=chosen.aisle or "A",
                    rack=chosen.rack or "1",
                    shelf=chosen.shelf or "1",
                    distance_from_prev=step_dist,
                )
            )
            seq += 1

        return PickPathPlan(
            warehouse_id=warehouse_id,
            total_stops=len(ordered_stops),
            total_manhattan_distance=total_dist,
            stops=ordered_stops,
        )
