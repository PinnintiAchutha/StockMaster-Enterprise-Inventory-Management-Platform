"""Interactive Plotly visualization builders for StockMaster."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def build_monthly_trends_chart(trends: list[dict[str, Any]]) -> go.Figure:
    """Build grouped bar + line chart for monthly sales vs purchases."""
    if not trends:
        return go.Figure().update_layout(title="Monthly Sales vs Purchases (No Data)")
    df = pd.DataFrame(trends)
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df["month"], y=df["sales"], name="Sales Revenue", marker_color="#1e40af"))
    fig.add_trace(go.Bar(x=df["month"], y=df["purchases"], name="Purchase Spend", marker_color="#0d9488"))
    fig.add_trace(
        go.Scatter(
            x=df["month"],
            y=df["net_margin"],
            name="Net Cash Margin",
            mode="lines+markers",
            line={"color": "#f59e0b", "width": 3},
        )
    )
    fig.update_layout(
        title="Monthly Sales, Purchases & Margin",
        barmode="group",
        template="plotly_white",
        height=360,
        margin={"l": 20, "r": 20, "t": 45, "b": 20},
    )
    return fig


def build_category_distribution_chart(dist: list[dict[str, Any]]) -> go.Figure:
    """Build donut chart of inventory value by category."""
    if not dist:
        return go.Figure().update_layout(title="Category Distribution (No Data)")
    df = pd.DataFrame(dist)
    fig = px.pie(
        df,
        names="category",
        values="value",
        hole=0.45,
        title="Inventory Value by Category",
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_layout(template="plotly_white", height=360, margin={"l": 20, "r": 20, "t": 45, "b": 20})
    return fig


def build_warehouse_utilization_chart(util: list[dict[str, Any]]) -> go.Figure:
    """Build horizontal bar chart for warehouse capacity utilization."""
    if not util:
        return go.Figure().update_layout(title="Warehouse Utilization (No Data)")
    df = pd.DataFrame(util)
    fig = px.bar(
        df,
        x="utilization_percent",
        y="warehouse_name",
        orientation="h",
        text="utilization_percent",
        title="Warehouse Capacity Utilization (%)",
        color="utilization_percent",
        color_continuous_scale="Blues",
    )
    fig.update_layout(template="plotly_white", height=340, margin={"l": 20, "r": 20, "t": 45, "b": 20})
    return fig


def build_forecast_chart(forecast_data: dict[str, Any]) -> go.Figure:
    """Build demand forecast chart with upper/lower confidence bands."""
    points = forecast_data.get("forecast", [])
    if not points:
        return go.Figure().update_layout(title="Demand Forecast (No Data)")
    df = pd.DataFrame(points)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["period_label"],
            y=df["upper_bound"],
            mode="lines",
            line={"width": 0},
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["period_label"],
            y=df["lower_bound"],
            mode="lines",
            fill="tonexty",
            fillcolor="rgba(30, 64, 175, 0.15)",
            line={"width": 0},
            name="Confidence Band",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["period_label"],
            y=df["predicted_units"],
            mode="lines+markers",
            name="Predicted Demand",
            line={"color": "#1e40af", "width": 3},
        )
    )
    fig.update_layout(
        title=f"Demand Forecast: {forecast_data.get('product_name', '')}",
        template="plotly_white",
        height=360,
        margin={"l": 20, "r": 20, "t": 45, "b": 20},
    )
    return fig
