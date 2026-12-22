"""Streamlit UI page for Predictive Stockout Risk, Turnover, Dead Stock, Audits, and Budgets."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from stockmaster.frontend.api_client import StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_risk_and_audits_page(client: StockMasterAPIClient) -> None:
    """Render Phase 4 predictive risk, turnover, dead stock disposition, packing, and budgets UI."""
    render_page_header(
        "Risk Intelligence, Audits & Budgets",
        "Predictive stockout scoring, turnover/DIO, dead stock recovery, packing slips, and budgets",
    )

    tabs = st.tabs(
        [
            "Stockout Risk",
            "Inventory Turnover & DIO",
            "Dead Stock Disposition",
            "Packing Slips",
            "Purchase Budgets & Credit",
        ]
    )

    with tabs[0]:
        risks = client.get("/intelligence-pro/stockout-risk") or []
        if risks:
            df = pd.DataFrame(risks)
            st.plotly_chart(
                px.bar(df.head(15), x="sku", y="risk_score", color="risk_tier", title="Top 15 Stockout Risk SKUs"),
                use_container_width=True,
            )
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tabs[1]:
        turn = client.get("/intelligence-pro/turnover") or {}
        m1, m2, m3 = st.columns(3)
        m1.metric("Overall Turnover", f"{turn.get('overall_turnover_ratio', 0)}x")
        m2.metric("Overall DIO", f"{turn.get('overall_dio_days') or 'N/A'} days")
        m3.metric("Total Inventory Value", f"${turn.get('total_inventory_value', 0):,.2f}")
        if turn.get("items"):
            st.dataframe(pd.DataFrame(turn["items"]), use_container_width=True, hide_index=True)

    with tabs[2]:
        disp = client.get("/intelligence-pro/dead-stock-disposition") or {}
        c1, c2, c3 = st.columns(3)
        c1.metric("Dead SKUs", disp.get("dead_sku_count", 0))
        c2.metric("Tied-Up Capital", f"${disp.get('total_tied_up_capital', 0):,.2f}")
        c3.metric("Expected Recovery", f"${disp.get('estimated_recovery_value', 0):,.2f}")
        if disp.get("items"):
            st.dataframe(pd.DataFrame(disp["items"]), use_container_width=True, hide_index=True)

    with tabs[3]:
        slips = client.get("/warehouse-p4/packing-slips") or []
        if slips:
            st.dataframe(pd.DataFrame(slips), use_container_width=True, hide_index=True)
        else:
            st.info("No packing slips created yet.")

    with tabs[4]:
        budgets = client.get("/operations-p4/purchase-budgets") or []
        if budgets:
            st.subheader("Department Purchase Budgets")
            st.dataframe(pd.DataFrame(budgets), use_container_width=True, hide_index=True)
        exposure = client.get("/operations-p4/customers/credit-exposure") or []
        if exposure:
            st.subheader("Customer Credit Exposure")
            st.dataframe(pd.DataFrame(exposure), use_container_width=True, hide_index=True)
