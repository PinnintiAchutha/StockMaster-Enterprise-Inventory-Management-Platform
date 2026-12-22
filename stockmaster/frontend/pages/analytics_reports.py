"""Analytics, Local Demand Forecasting, Valuation, and Enterprise Reporting page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.components.charts import build_forecast_chart
from stockmaster.frontend.styles import render_page_header


def render_analytics_reports_page(client: StockMasterAPIClient) -> None:
    """Render demand forecasting, profitability, valuation, and report exports."""
    render_page_header(
        "Analytics, Forecasting & Enterprise Reports",
        "Local NumPy demand forecasting, FIFO vs WAC valuation, profitability, and PDF/Excel/CSV/JSON exports",
    )

    tabs = st.tabs(["Demand Forecasting", "Profitability & Velocity", "Valuation (FIFO vs WAC)", "Export Reports"])

    with tabs[0]:
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        if products:
            p_map = {f"{p['sku']} - {p['name']}": p["id"] for p in products}
            c1, c2 = st.columns([2, 1])
            sel_p = c1.selectbox("Select Product for Demand Forecast", list(p_map.keys()))
            horizon = c2.slider("Forecast Horizon (Days)", 7, 60, 14)
            fc = client.get(f"/analytics/forecast/{p_map[sel_p]}", params={"horizon_days": horizon})
            m1, m2, m3 = st.columns(3)
            m1.metric("Historical Daily Avg", f"{fc['historical_daily_avg']} units")
            m2.metric("Recommended Safety Stock", f"{fc['safety_stock']} units")
            m3.metric("Days of Supply", f"{fc['days_of_supply'] or 'N/A'}")
            st.plotly_chart(build_forecast_chart(fc), use_container_width=True)

    with tabs[1]:
        prof = client.get("/analytics/profitability") or []
        if prof:
            st.dataframe(pd.DataFrame(prof), use_container_width=True, hide_index=True)

    with tabs[2]:
        val = client.get("/analytics/valuation") or []
        if val:
            st.dataframe(pd.DataFrame(val), use_container_width=True, hide_index=True)

    with tabs[3]:
        types_res = client.get("/reports/types") or {}
        report_types = types_res.get("report_types", ["daily_inventory"])
        c1, c2 = st.columns(2)
        rep_type = c1.selectbox("Report Type", report_types)
        exp_fmt = c2.selectbox("Export Format", ["pdf", "xlsx", "csv", "json"])

        if st.button("Preview Report"):
            rows = client.get(f"/reports/preview/{rep_type}") or []
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            else:
                st.info("No records for this report.")

        if st.button("Generate & Download Report", type="primary"):
            try:
                content = client.post(
                    "/reports/generate",
                    json={"report_type": rep_type, "export_format": exp_fmt},
                )
                mime_map = {
                    "pdf": "application/pdf",
                    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "csv": "text/csv",
                    "json": "application/json",
                }
                st.download_button(
                    f"Download {rep_type}.{exp_fmt}",
                    data=content if isinstance(content, (bytes, str)) else str(content),
                    file_name=f"stockmaster_{rep_type}.{exp_fmt}",
                    mime=mime_map.get(exp_fmt, "application/octet-stream"),
                )
            except APIClientError as exc:
                st.error(exc.message)
