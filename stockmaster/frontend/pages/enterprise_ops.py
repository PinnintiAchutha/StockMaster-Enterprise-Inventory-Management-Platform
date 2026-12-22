"""Enterprise Operations UI: Multi-Tenant, Branch P&L, Financial Recon, Employee Activity, Shelf-Life."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_enterprise_ops_page(client: StockMasterAPIClient) -> None:
    """Render multi-tenant orgs, branch P&L, financial reconciliation, employee activity, and shelf-life."""
    render_page_header(
        "Enterprise Operations & Governance",
        "Multi-tenant organizations, branch P&L, financial reconciliation, employee monitoring, and shelf-life",
    )

    tabs = st.tabs(
        [
            "Multi-Tenant Orgs",
            "Branch P&L & Budgets",
            "Financial Reconciliation",
            "Employee Activity",
            "Shelf-Life & Quarantine",
        ]
    )

    with tabs[0]:
        orgs = client.get("/tenants") or []
        if orgs:
            st.dataframe(pd.DataFrame(orgs), use_container_width=True, hide_index=True)
        with st.expander("Register Tenant Organization"), st.form("org_form"):
            code = st.text_input("Org Code *")
            name = st.text_input("Org Name *")
            slug = st.text_input("Slug *", placeholder="acme-corp")
            tier = st.selectbox("Plan Tier", ["enterprise", "growth", "starter"])
            if st.form_submit_button("Create Organization", type="primary"):
                try:
                    client.post(
                        "/tenants",
                        json={"code": code, "name": name, "slug": slug, "plan_tier": tier},
                    )
                    st.success("Tenant organization created.")
                    st.rerun()
                except APIClientError as exc:
                    st.error(exc.message)

    with tabs[1]:
        pnl = client.get("/branches/pnl/comparison") or []
        if pnl:
            st.dataframe(pd.DataFrame(pnl), use_container_width=True, hide_index=True)

    with tabs[2]:
        c1, c2 = st.columns(2)
        start_d = c1.date_input("Period Start", value=date.today() - timedelta(days=30))
        end_d = c2.date_input("Period End", value=date.today())
        if st.button("Run Financial Reconciliation", type="primary"):
            res = client.post(
                "/finance/reconcile",
                json={"period_start": start_d.isoformat(), "period_end": end_d.isoformat()},
            )
            st.success(f"Reconciliation {res['run_number']} status: {res['status']}")
            st.json(res)
        tb = client.get("/finance/trial-balance") or []
        if tb:
            st.subheader("GL Trial Balance")
            st.dataframe(pd.DataFrame(tb), use_container_width=True, hide_index=True)

    with tabs[3]:
        days = st.slider("Activity Lookback (Days)", 7, 180, 30)
        act = client.get("/finance/employee-activity", params={"lookback_days": days}) or []
        if act:
            st.dataframe(pd.DataFrame(act), use_container_width=True, hide_index=True)

    with tabs[4]:
        sl = client.get("/valuation/shelf-life") or []
        if sl:
            st.dataframe(pd.DataFrame(sl), use_container_width=True, hide_index=True)
        else:
            st.info("No active perishable batches with expiry dates.")
