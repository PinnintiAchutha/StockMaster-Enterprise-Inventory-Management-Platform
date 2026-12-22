"""Streamlit UI page for Quality Control, Commissions, Alert Rules & Landed Cost."""

from __future__ import annotations

import streamlit as st

from stockmaster.frontend.api_client import StockMasterAPIClient


def render_quality_commissions_page(client: StockMasterAPIClient) -> None:
    """Render Phase 4 Quality Control, Commissions, Alert Rules, and Landed Cost hub."""
    st.title("Quality Control, Commissions & Landed Cost")

    tab_qc, tab_comm, tab_alerts, tab_lc = st.tabs(
        ["Quality Control & Rebates", "Territories & Commissions", "Local Alert Rules", "Landed Cost & FX"]
    )

    with tab_qc:
        st.subheader("Quality Inspection Lots")
        lots = client.get("/quality-control/lots")
        if lots:
            st.dataframe(lots, use_container_width=True)
        else:
            st.info("No quality inspection lots recorded yet.")

        st.subheader("Supplier Volume Rebate Agreements")
        rebates = client.get("/quality-control/rebates")
        if rebates:
            st.dataframe(rebates, use_container_width=True)
        else:
            st.info("No supplier rebate agreements configured.")

    with tab_comm:
        st.subheader("Sales Territories")
        territories = client.get("/enterprise-ops/territories")
        if territories:
            st.dataframe(territories, use_container_width=True)
        else:
            st.info("No sales territories defined.")

        st.subheader("Commission Ledger")
        ledger = client.get("/enterprise-ops/commissions/ledger")
        if ledger:
            st.dataframe(ledger, use_container_width=True)
        else:
            st.info("No commission ledger entries yet.")

    with tab_alerts:
        st.subheader("Local Threshold Alert Rules")
        rules = client.get("/enterprise-ops/alert-rules")
        if rules:
            st.dataframe(rules, use_container_width=True)
        else:
            st.info("No local alert rules configured.")

    with tab_lc:
        st.subheader("Offline FX Exchange Rates")
        rates = client.get("/landed-cost/fx-rates")
        if rates:
            st.dataframe(rates, use_container_width=True)
        else:
            st.info("No offline FX rates registered.")

        st.subheader("Landed Cost Vouchers")
        vouchers = client.get("/landed-cost/vouchers")
        if vouchers:
            st.dataframe(vouchers, use_container_width=True)
        else:
            st.info("No landed cost vouchers created yet.")
