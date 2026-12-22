"""Main enterprise dashboard page with KPIs, filters, and interactive Plotly charts."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.components.charts import (
    build_category_distribution_chart,
    build_monthly_trends_chart,
    build_warehouse_utilization_chart,
)
from stockmaster.frontend.styles import render_page_header


def render_dashboard_page(client: StockMasterAPIClient) -> None:
    """Render the executive inventory dashboard."""
    render_page_header(
        "Executive Inventory Dashboard",
        "Real-time stock valuation, order velocity, warehouse utilization, and reorder alerts",
    )

    try:
        warehouses = client.get("/warehouses") or []
        categories = client.get("/categories") or []
    except APIClientError as exc:
        st.error(f"Failed to load filter options: {exc.message}")
        return

    f1, f2 = st.columns(2)
    with f1:
        wh_options = {"All Warehouses": None} | {w["name"]: w["id"] for w in warehouses}
        selected_wh = st.selectbox("Filter by Warehouse", list(wh_options.keys()))
        wh_id = wh_options[selected_wh]
    with f2:
        cat_options = {"All Categories": None} | {c["name"]: c["id"] for c in categories}
        selected_cat = st.selectbox("Filter by Category", list(cat_options.keys()))
        cat_id = cat_options[selected_cat]

    kpis = client.get("/analytics/kpis", params={"warehouse_id": wh_id, "category_id": cat_id})
    trends = client.get("/analytics/monthly-trends") or []
    cat_dist = client.get("/analytics/category-distribution") or []
    wh_util = client.get("/warehouses/utilization") or []
    reorders = client.get("/analytics/reorder-suggestions", params={"warehouse_id": wh_id}) or []

    r1 = st.columns(5)
    r1[0].metric("Total Products", f"{kpis['total_products']:,}")
    r1[1].metric("Inventory Value", f"${float(kpis['total_inventory_value']):,.2f}")
    r1[2].metric("Available Units", f"{kpis['available_stock_units']:,}")
    r1[3].metric("Monthly Revenue", f"${float(kpis['monthly_revenue']):,.2f}")
    r1[4].metric("Inventory Turnover", f"{kpis['inventory_turnover_ratio']}x")

    r2 = st.columns(5)
    r2[0].metric("Low Stock SKUs", kpis["low_stock_products"])
    r2[1].metric("Out of Stock SKUs", kpis["out_of_stock_products"])
    r2[2].metric("Pending POs", kpis["pending_purchase_orders"])
    r2[3].metric("Expiring Batches", kpis["expiring_batches_count"])
    r2[4].metric("Damaged / Loss Units", kpis["damaged_loss_units"])

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(build_monthly_trends_chart(trends), use_container_width=True)
    with c2:
        st.plotly_chart(build_category_distribution_chart(cat_dist), use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(build_warehouse_utilization_chart(wh_util), use_container_width=True)
    with c4:
        st.subheader("Automatic Reorder Suggestions")
        if reorders:
            st.dataframe(pd.DataFrame(reorders), use_container_width=True, hide_index=True)
        else:
            st.success("All products are above configured reorder levels.")
