"""Inventory balances, movements, adjustments, reconciliations, batches, and serials page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_inventory_page(client: StockMasterAPIClient) -> None:
    """Render inventory control and ledger operations."""
    render_page_header(
        "Inventory & Stock Control",
        "Real-time stock balances, immutable movement ledger, adjustments, audits, and batch tracking",
    )

    tabs = st.tabs(["Stock Balances", "Movement Ledger", "Adjust Stock", "Reconcile Audit", "Batches & Expiry"])

    with tabs[0]:
        inv_res = client.get("/inventory", params={"page": 1, "page_size": 100})
        items = inv_res.get("items", [])
        if items:
            st.dataframe(pd.DataFrame(items), use_container_width=True, hide_index=True)
        else:
            st.info("No inventory records yet.")

    with tabs[1]:
        mv_res = client.get("/inventory/movements", params={"page": 1, "page_size": 100})
        mvs = mv_res.get("items", [])
        if mvs:
            st.dataframe(pd.DataFrame(mvs), use_container_width=True, hide_index=True)
        else:
            st.info("No stock movements recorded.")

    with tabs[2]:
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        warehouses = client.get("/warehouses") or []
        if products and warehouses:
            with st.form("adj_form"):
                p_map = {f"{p['sku']} - {p['name']}": p["id"] for p in products}
                w_map = {w["name"]: w["id"] for w in warehouses}
                sel_p = st.selectbox("Product", list(p_map.keys()))
                sel_w = st.selectbox("Warehouse", list(w_map.keys()))
                reason = st.selectbox(
                    "Reason",
                    ["cycle_count", "found_stock", "damaged", "expired", "theft_loss", "correction"],
                )
                delta = st.number_input("Quantity Delta (+/-)", value=1, step=1)
                notes = st.text_input("Audit Notes")
                if st.form_submit_button("Apply Adjustment", type="primary"):
                    try:
                        res = client.post(
                            "/inventory/adjustments",
                            json={
                                "product_id": p_map[sel_p],
                                "warehouse_id": w_map[sel_w],
                                "reason": reason,
                                "quantity_delta": int(delta),
                                "notes": notes or None,
                            },
                        )
                        st.success(f"Adjustment {res['adjustment_number']} applied. New qty: {res['quantity_after']}.")
                    except APIClientError as exc:
                        st.error(exc.message)

    with tabs[3]:
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        warehouses = client.get("/warehouses") or []
        if products and warehouses:
            with st.form("recon_form"):
                p_map = {f"{p['sku']} - {p['name']}": p["id"] for p in products}
                w_map = {w["name"]: w["id"] for w in warehouses}
                sel_p = st.selectbox("Product to Reconcile", list(p_map.keys()))
                sel_w = st.selectbox("Warehouse", list(w_map.keys()))
                counted = st.number_input("Physical Counted Quantity", min_value=0, value=0)
                notes = st.text_input("Reconciliation Notes")
                if st.form_submit_button("Submit Physical Count", type="primary"):
                    try:
                        res = client.post(
                            "/inventory/reconciliations",
                            json={
                                "product_id": p_map[sel_p],
                                "warehouse_id": w_map[sel_w],
                                "counted_quantity": int(counted),
                                "notes": notes or None,
                            },
                        )
                        st.success(
                            f"Reconciled ({res['reconciliation_number']}): discrepancy = {res['discrepancy']} units."
                        )
                    except APIClientError as exc:
                        st.error(exc.message)

    with tabs[4]:
        exp_days = st.slider("Expiry Warning Window (Days)", 7, 180, 30)
        expiring = client.get("/inventory/batches/expiring", params={"days": exp_days}) or []
        st.subheader(f"Batches Expiring Within {exp_days} Days")
        if expiring:
            st.dataframe(pd.DataFrame(expiring), use_container_width=True, hide_index=True)
        else:
            st.success("No batches expiring within the selected window.")
