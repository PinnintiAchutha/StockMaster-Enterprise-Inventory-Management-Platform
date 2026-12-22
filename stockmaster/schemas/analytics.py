"""Analytics, forecasting, and dashboard KPI schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class DashboardKPIs(BaseModel):
    """Top-level enterprise inventory dashboard metrics."""

    total_products: int
    total_categories: int
    total_suppliers: int
    total_customers: int
    total_warehouses: int
    total_inventory_value: Decimal
    available_stock_units: int
    reserved_stock_units: int
    low_stock_products: int
    out_of_stock_products: int
    overstock_products: int
    pending_purchase_orders: int
    completed_purchases: int
    total_sales_orders: int
    monthly_revenue: Decimal
    inventory_turnover_ratio: float
    expiring_batches_count: int
    damaged_loss_units: int


class ReorderSuggestionItem(BaseModel):
    """Actionable reorder suggestion for a product."""

    product_id: int
    sku: str
    product_name: str
    warehouse_id: int
    warehouse_name: str
    current_available: int
    reorder_level: int
    suggested_order_qty: int
    estimated_cost: Decimal
    urgency: str


class DemandForecastPoint(BaseModel):
    """Local time-series demand forecast point."""

    period_label: str
    predicted_units: float
    lower_bound: float
    upper_bound: float


class ProductForecastResponse(BaseModel):
    """Demand forecast for a specific product."""

    product_id: int
    sku: str
    product_name: str
    historical_daily_avg: float
    trend_slope: float
    safety_stock: int
    days_of_supply: float | None
    forecast_horizon_days: int
    forecast: list[DemandForecastPoint] = Field(default_factory=list)


class ProductProfitabilityItem(BaseModel):
    """Profitability & velocity metrics per product."""

    product_id: int
    sku: str
    product_name: str
    units_sold: int
    revenue: Decimal
    cogs: Decimal
    gross_profit: Decimal
    margin_percent: float
    velocity_class: str


class SupplierPerformanceItem(BaseModel):
    """Supplier reliability and volume metrics."""

    supplier_id: int
    supplier_code: str
    supplier_name: str
    total_orders: int
    completed_orders: int
    on_time_rate_percent: float
    total_spend: Decimal
    rating: Decimal


class ValuationSummaryItem(BaseModel):
    """FIFO vs Weighted Average valuation comparison per product."""

    product_id: int
    sku: str
    product_name: str
    total_quantity: int
    weighted_average_value: Decimal
    fifo_value: Decimal
    variance: Decimal


class ReportRequest(BaseModel):
    """Parameters for generating and exporting an enterprise report."""

    report_type: str
    export_format: str = Field(default="json", pattern="^(json|csv|xlsx|pdf)$")
    start_date: date | None = None
    end_date: date | None = None
    warehouse_id: int | None = None
    category_id: int | None = None
