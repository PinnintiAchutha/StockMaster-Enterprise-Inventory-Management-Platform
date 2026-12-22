"""Enterprise inventory analytics, local demand forecasting, and valuation service."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from stockmaster.core.config import get_settings
from stockmaster.core.constants import PurchaseOrderStatus, SalesOrderStatus, StockMovementType
from stockmaster.models import (
    Category,
    Customer,
    InventoryItem,
    Product,
    PurchaseOrder,
    SalesItem,
    SalesOrder,
    StockMovement,
    Supplier,
    Warehouse,
)
from stockmaster.repositories.inventory_repo import InventoryRepository, ProductBatchRepository
from stockmaster.repositories.product_repo import ProductRepository
from stockmaster.schemas.analytics import (
    DashboardKPIs,
    DemandForecastPoint,
    ProductForecastResponse,
    ProductProfitabilityItem,
    ReorderSuggestionItem,
    SupplierPerformanceItem,
    ValuationSummaryItem,
)
from stockmaster.services.inventory_service import InventoryService


class AnalyticsService:
    """Deterministic local analytics, forecasting, and intelligence engine."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.product_repo = ProductRepository(db)
        self.inv_repo = InventoryRepository(db)
        self.batch_repo = ProductBatchRepository(db)
        self.inventory_svc = InventoryService(db)

    def get_dashboard_kpis(
        self,
        *,
        warehouse_id: int | None = None,
        category_id: int | None = None,
    ) -> DashboardKPIs:
        """Compute real-time enterprise KPIs from actual database records."""
        prod_stmt = select(Product).where(Product.is_deleted.is_(False))
        if category_id is not None:
            prod_stmt = prod_stmt.where(Product.category_id == category_id)
        products = list(self.db.execute(prod_stmt).scalars().all())
        product_ids = {p.id for p in products}

        inv_stmt = select(InventoryItem)
        if warehouse_id is not None:
            inv_stmt = inv_stmt.where(InventoryItem.warehouse_id == warehouse_id)
        inv_items = [
            i for i in self.db.execute(inv_stmt).scalars().all() if i.product_id in product_ids
        ]

        qty_by_product: dict[int, int] = defaultdict(int)
        total_value = Decimal("0.00")
        total_on_hand = 0
        total_reserved = 0
        for item in inv_items:
            qty_by_product[item.product_id] += item.quantity_on_hand
            total_value += item.stock_value
            total_on_hand += item.quantity_on_hand
            total_reserved += item.quantity_reserved

        low_stock = 0
        out_of_stock = 0
        overstock = 0
        for p in products:
            qty = qty_by_product.get(p.id, 0)
            if qty <= 0:
                out_of_stock += 1
            elif qty <= p.min_stock:
                low_stock += 1
            elif qty > p.max_stock:
                overstock += 1

        total_categories = int(
            self.db.execute(
                select(func.count()).select_from(Category).where(Category.is_deleted.is_(False))
            ).scalar_one()
        )
        total_suppliers = int(
            self.db.execute(
                select(func.count()).select_from(Supplier).where(Supplier.is_deleted.is_(False))
            ).scalar_one()
        )
        total_customers = int(
            self.db.execute(
                select(func.count()).select_from(Customer).where(Customer.is_deleted.is_(False))
            ).scalar_one()
        )
        total_warehouses = int(
            self.db.execute(
                select(func.count()).select_from(Warehouse).where(Warehouse.is_deleted.is_(False))
            ).scalar_one()
        )

        pending_pos = int(
            self.db.execute(
                select(func.count())
                .select_from(PurchaseOrder)
                .where(
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.status.in_(
                        [
                            PurchaseOrderStatus.DRAFT.value,
                            PurchaseOrderStatus.SUBMITTED.value,
                            PurchaseOrderStatus.APPROVED.value,
                            PurchaseOrderStatus.PARTIALLY_RECEIVED.value,
                        ]
                    ),
                )
            ).scalar_one()
        )
        completed_pos = int(
            self.db.execute(
                select(func.count())
                .select_from(PurchaseOrder)
                .where(
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.status == PurchaseOrderStatus.RECEIVED.value,
                )
            ).scalar_one()
        )
        total_sales_orders = int(
            self.db.execute(
                select(func.count())
                .select_from(SalesOrder)
                .where(
                    SalesOrder.is_deleted.is_(False),
                    SalesOrder.status != SalesOrderStatus.CANCELLED.value,
                )
            ).scalar_one()
        )

        month_start = date.today().replace(day=1)
        monthly_rev = self.db.execute(
            select(func.coalesce(func.sum(SalesOrder.total_amount), 0)).where(
                SalesOrder.is_deleted.is_(False),
                SalesOrder.status != SalesOrderStatus.CANCELLED.value,
                SalesOrder.order_date >= month_start,
            )
        ).scalar_one()

        cogs_total = self.db.execute(
            select(
                func.coalesce(
                    func.sum(SalesItem.quantity_dispatched * SalesItem.cost_price_at_sale), 0
                )
            )
        ).scalar_one()
        avg_inv_val = float(total_value) if total_value > 0 else 1.0
        turnover = round(float(cogs_total) / avg_inv_val, 2) if float(cogs_total) > 0 else 0.0

        expiring_count = len(self.batch_repo.list_expiring_within(self.settings.expiry_warning_days))

        damaged_units = int(
            self.db.execute(
                select(func.coalesce(func.sum(func.abs(StockMovement.quantity_change)), 0)).where(
                    StockMovement.movement_type == StockMovementType.DAMAGE_LOSS.value
                )
            ).scalar_one()
        )

        return DashboardKPIs(
            total_products=len(products),
            total_categories=total_categories,
            total_suppliers=total_suppliers,
            total_customers=total_customers,
            total_warehouses=total_warehouses,
            total_inventory_value=round(total_value, 2),
            available_stock_units=max(0, total_on_hand - total_reserved),
            reserved_stock_units=total_reserved,
            low_stock_products=low_stock,
            out_of_stock_products=out_of_stock,
            overstock_products=overstock,
            pending_purchase_orders=pending_pos,
            completed_purchases=completed_pos,
            total_sales_orders=total_sales_orders,
            monthly_revenue=Decimal(str(round(float(monthly_rev), 2))),
            inventory_turnover_ratio=turnover,
            expiring_batches_count=expiring_count,
            damaged_loss_units=damaged_units,
        )

    def get_reorder_suggestions(self, *, warehouse_id: int | None = None) -> list[ReorderSuggestionItem]:
        """Identify products at or below reorder level and compute recommended PO quantities."""
        products = self.product_repo.list_all()
        warehouses = {
            w.id: w.name
            for w in self.db.execute(
                select(Warehouse).where(Warehouse.is_deleted.is_(False))
            ).scalars().all()
        }
        if warehouse_id is not None:
            warehouses = {k: v for k, v in warehouses.items() if k == warehouse_id}

        suggestions: list[ReorderSuggestionItem] = []
        for product in products:
            for wh_id, wh_name in warehouses.items():
                inv = self.inv_repo.get_by_product_warehouse(product.id, wh_id)
                available = inv.quantity_available if inv else 0
                incoming = inv.quantity_incoming if inv else 0
                projected = available + incoming
                if projected <= product.reorder_level:
                    needed = max(product.reorder_quantity, product.max_stock - projected)
                    urgency = (
                        "critical"
                        if available <= 0
                        else ("high" if available <= product.min_stock else "medium")
                    )
                    suggestions.append(
                        ReorderSuggestionItem(
                            product_id=product.id,
                            sku=product.sku,
                            product_name=product.name,
                            warehouse_id=wh_id,
                            warehouse_name=wh_name,
                            current_available=available,
                            reorder_level=product.reorder_level,
                            suggested_order_qty=needed,
                            estimated_cost=round(Decimal(needed) * product.purchase_price, 2),
                            urgency=urgency,
                        )
                    )
        suggestions.sort(key=lambda s: (0 if s.urgency == "critical" else 1 if s.urgency == "high" else 2, s.current_available))
        return suggestions

    def get_dead_stock_products(self, days: int | None = None) -> list[dict[str, Any]]:
        """Identify products with stock on hand but zero outbound movements in the last N days."""
        lookback = days or self.settings.dead_stock_days
        cutoff = datetime.now(UTC) - timedelta(days=lookback)

        active_product_ids = set(
            self.db.execute(
                select(StockMovement.product_id)
                .where(
                    StockMovement.movement_type == StockMovementType.SALES_DISPATCH.value,
                    StockMovement.occurred_at >= cutoff,
                )
                .distinct()
            ).scalars().all()
        )

        dead_items: list[dict[str, Any]] = []
        for product in self.product_repo.list_all():
            if product.id in active_product_ids:
                continue
            on_hand = self.inv_repo.get_total_on_hand(product.id)
            if on_hand > 0:
                dead_items.append(
                    {
                        "product_id": product.id,
                        "sku": product.sku,
                        "name": product.name,
                        "quantity_on_hand": on_hand,
                        "tied_up_value": float(round(Decimal(on_hand) * product.purchase_price, 2)),
                        "lookback_days": lookback,
                    }
                )
        return dead_items

    def forecast_product_demand(
        self,
        product_id: int,
        *,
        lookback_days: int = 60,
        horizon_days: int = 14,
    ) -> ProductForecastResponse:
        """Forecast product demand locally using NumPy linear trend + safety stock."""
        product = self.product_repo.get_or_404(product_id)
        today = date.today()
        start_date = today - timedelta(days=lookback_days)

        stmt = (
            select(StockMovement)
            .where(
                StockMovement.product_id == product_id,
                StockMovement.movement_type == StockMovementType.SALES_DISPATCH.value,
                StockMovement.occurred_at >= datetime.combine(start_date, datetime.min.time(), tzinfo=UTC),
            )
        )
        movements = list(self.db.execute(stmt).scalars().all())

        daily_sales: dict[date, int] = defaultdict(int)
        for mv in movements:
            mv_date = mv.occurred_at.date()
            daily_sales[mv_date] += abs(mv.quantity_change)

        series = np.array(
            [float(daily_sales.get(start_date + timedelta(days=i), 0)) for i in range(lookback_days)],
            dtype=float,
        )
        avg_daily = float(np.mean(series)) if len(series) > 0 else 0.0
        std_daily = float(np.std(series)) if len(series) > 0 else 0.0

        x = np.arange(len(series), dtype=float)
        if len(series) >= 2 and np.any(series > 0):
            slope, intercept = np.polyfit(x, series, 1)
        else:
            slope, intercept = 0.0, avg_daily

        safety_stock = int(round(1.65 * std_daily * np.sqrt(max(1, product.lead_time_days))))
        on_hand = self.inv_repo.get_total_on_hand(product_id)
        days_of_supply = round(on_hand / avg_daily, 1) if avg_daily > 0 else None

        forecast_points: list[DemandForecastPoint] = []
        for step in range(1, horizon_days + 1):
            future_idx = len(series) + step - 1
            pred = max(0.0, float(slope * future_idx + intercept))
            margin = 1.28 * std_daily
            forecast_points.append(
                DemandForecastPoint(
                    period_label=(today + timedelta(days=step)).isoformat(),
                    predicted_units=round(pred, 2),
                    lower_bound=round(max(0.0, pred - margin), 2),
                    upper_bound=round(pred + margin, 2),
                )
            )

        return ProductForecastResponse(
            product_id=product.id,
            sku=product.sku,
            product_name=product.name,
            historical_daily_avg=round(avg_daily, 2),
            trend_slope=round(float(slope), 4),
            safety_stock=safety_stock,
            days_of_supply=days_of_supply,
            forecast_horizon_days=horizon_days,
            forecast=forecast_points,
        )

    def get_product_profitability(self) -> list[ProductProfitabilityItem]:
        """Calculate revenue, COGS, gross profit, margin, and velocity class per product."""
        products = self.product_repo.list_all()
        sales_items = list(self.db.execute(select(SalesItem)).scalars().all())

        agg: dict[int, dict[str, Any]] = defaultdict(
            lambda: {"units": 0, "revenue": Decimal("0.00"), "cogs": Decimal("0.00")}
        )
        for item in sales_items:
            qty = item.quantity_ordered
            agg[item.product_id]["units"] += qty
            agg[item.product_id]["revenue"] += item.line_total
            agg[item.product_id]["cogs"] += Decimal(qty) * item.cost_price_at_sale

        max_units = max((v["units"] for v in agg.values()), default=0)
        results: list[ProductProfitabilityItem] = []
        for p in products:
            stats = agg.get(p.id, {"units": 0, "revenue": Decimal("0.00"), "cogs": Decimal("0.00")})
            rev = round(stats["revenue"], 2)
            cogs = round(stats["cogs"], 2)
            profit = round(rev - cogs, 2)
            margin = round((float(profit) / float(rev)) * 100.0, 2) if rev > 0 else 0.0
            units = stats["units"]
            if max_units == 0 or units == 0:
                velocity = "slow"
            elif units >= max_units * 0.6:
                velocity = "fast"
            elif units >= max_units * 0.2:
                velocity = "medium"
            else:
                velocity = "slow"

            results.append(
                ProductProfitabilityItem(
                    product_id=p.id,
                    sku=p.sku,
                    product_name=p.name,
                    units_sold=units,
                    revenue=rev,
                    cogs=cogs,
                    gross_profit=profit,
                    margin_percent=margin,
                    velocity_class=velocity,
                )
            )
        results.sort(key=lambda r: r.revenue, reverse=True)
        return results

    def get_supplier_performance(self) -> list[SupplierPerformanceItem]:
        """Compute supplier order volume, completion rate, and total spend."""
        suppliers = list(
            self.db.execute(select(Supplier).where(Supplier.is_deleted.is_(False))).scalars().all()
        )
        pos = list(
            self.db.execute(
                select(PurchaseOrder).where(PurchaseOrder.is_deleted.is_(False))
            ).scalars().all()
        )
        by_sup: dict[int, list[PurchaseOrder]] = defaultdict(list)
        for po in pos:
            by_sup[po.supplier_id].append(po)

        results: list[SupplierPerformanceItem] = []
        for sup in suppliers:
            sup_pos = by_sup.get(sup.id, [])
            total = len(sup_pos)
            completed = sum(1 for p in sup_pos if p.status == PurchaseOrderStatus.RECEIVED.value)
            on_time = sum(
                1
                for p in sup_pos
                if p.status == PurchaseOrderStatus.RECEIVED.value
                and (
                    p.expected_delivery_date is None
                    or (p.received_date is not None and p.received_date <= p.expected_delivery_date)
                )
            )
            rate = round((on_time / completed) * 100.0, 2) if completed > 0 else 100.0
            spend = sum((p.total_amount for p in sup_pos), Decimal("0.00"))
            results.append(
                SupplierPerformanceItem(
                    supplier_id=sup.id,
                    supplier_code=sup.code,
                    supplier_name=sup.name,
                    total_orders=total,
                    completed_orders=completed,
                    on_time_rate_percent=rate,
                    total_spend=round(spend, 2),
                    rating=sup.rating,
                )
            )
        return results

    def get_valuation_comparison(self) -> list[ValuationSummaryItem]:
        """Compare Weighted Average vs FIFO valuation across all products."""
        results: list[ValuationSummaryItem] = []
        for product in self.product_repo.list_all():
            inv_items = self.inv_repo.list_by_product(product.id)
            total_qty = sum(i.quantity_on_hand for i in inv_items)
            wac_val = round(sum((i.stock_value for i in inv_items), Decimal("0.00")), 2)
            fifo_val = self.inventory_svc.calculate_fifo_valuation(product.id)
            results.append(
                ValuationSummaryItem(
                    product_id=product.id,
                    sku=product.sku,
                    product_name=product.name,
                    total_quantity=total_qty,
                    weighted_average_value=wac_val,
                    fifo_value=fifo_val,
                    variance=round(fifo_val - wac_val, 2),
                )
            )
        return results

    def get_monthly_trends(self) -> list[dict[str, Any]]:
        """Aggregate monthly sales revenue and purchase spend for dashboard charts."""
        sales = list(
            self.db.execute(
                select(SalesOrder).where(
                    SalesOrder.is_deleted.is_(False),
                    SalesOrder.status != SalesOrderStatus.CANCELLED.value,
                )
            ).scalars().all()
        )
        purchases = list(
            self.db.execute(
                select(PurchaseOrder).where(
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.status != PurchaseOrderStatus.CANCELLED.value,
                )
            ).scalars().all()
        )
        months: dict[str, dict[str, float]] = defaultdict(lambda: {"sales": 0.0, "purchases": 0.0})
        for s in sales:
            key = s.order_date.strftime("%Y-%m")
            months[key]["sales"] += float(s.total_amount)
        for p in purchases:
            key = p.order_date.strftime("%Y-%m")
            months[key]["purchases"] += float(p.total_amount)

        return [
            {
                "month": m,
                "sales": round(vals["sales"], 2),
                "purchases": round(vals["purchases"], 2),
                "net_margin": round(vals["sales"] - vals["purchases"], 2),
            }
            for m, vals in sorted(months.items())
        ]

    def get_category_distribution(self) -> list[dict[str, Any]]:
        """Aggregate product count and stock value by category."""
        categories = {
            c.id: c.name
            for c in self.db.execute(
                select(Category).where(Category.is_deleted.is_(False))
            ).scalars().all()
        }
        products = self.product_repo.list_all()
        inv_by_prod: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
        qty_by_prod: dict[int, int] = defaultdict(int)
        for inv in self.db.execute(select(InventoryItem)).scalars().all():
            inv_by_prod[inv.product_id] += inv.stock_value
            qty_by_prod[inv.product_id] += inv.quantity_on_hand

        by_cat: dict[str, dict[str, Any]] = defaultdict(lambda: {"products": 0, "units": 0, "value": 0.0})
        for p in products:
            cat_name = categories.get(p.category_id, "Uncategorized") if p.category_id else "Uncategorized"
            by_cat[cat_name]["products"] += 1
            by_cat[cat_name]["units"] += qty_by_prod.get(p.id, 0)
            by_cat[cat_name]["value"] += float(inv_by_prod.get(p.id, Decimal("0.00")))

        return [
            {"category": k, "products": v["products"], "units": v["units"], "value": round(v["value"], 2)}
            for k, v in sorted(by_cat.items())
        ]
