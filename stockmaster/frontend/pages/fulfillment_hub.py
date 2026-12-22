"""Fulfillment Hub UI: Reservations, Backorders, Pick-Pack-Ship Waves, and RMA Refunds."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_fulfillment_hub_page(client: StockMasterAPIClient) -> None:
    """Render stock reservations, backorder queue, Pick-Pack-Ship waves, and RMA management."""
    render_page_header(
        "Fulfillment Hub & Returns (RMA)",
        "Manage stock reservations, customer backorders, Pick-Pack-Ship waves, and RMA refunds",
    )

    tabs = st.tabs(["Stock Reservations", "Backorders", "Pick-Pack-Ship Waves", "RMA Returns & Refunds"])

    with tabs[0]:
        res_list = client.get("/fulfillment/reservations") or []
        if res_list:
            st.dataframe(pd.DataFrame(res_list), use_container_width=True, hide_index=True)
        else:
            st.info("No stock reservations found.")
        if st.button("Expire Stale Reservations"):
            out = client.post("/fulfillment/reservations/expire-stale")
            st.success(f"Expired {out['expired_count']} stale reservations.")

    with tabs[1]:
        bos = client.get("/fulfillment/backorders") or []
        if bos:
            st.dataframe(pd.DataFrame(bos), use_container_width=True, hide_index=True)
        else:
            st.info("No backorders in queue.")

    with tabs[2]:
        waves = client.get("/commerce/waves") or []
        if waves:
            st.dataframe(pd.DataFrame(waves), use_container_width=True, hide_index=True)
        else:
            st.info("No fulfillment waves started yet.")

    with tabs[3]:
        rmas = client.get("/commerce/rma") or []
        if rmas:
            st.dataframe(pd.DataFrame(rmas), use_container_width=True, hide_index=True)
        else:
            st.info("No RMA requests found.")
        with st.expander("Submit New RMA"):
            sos = client.get("/sales/orders", params={"page": 1, "page_size": 100}).get("items", [])
            prods = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
            if sos and prods:
                with st.form("rma_form"):
                    so_map = {s["so_number"]: s["id"] for s in sos}
                    p_map = {f"{p['sku']} - {p['name']}": p["id"] for p in prods}
                    sel_so = st.selectbox("Sales Order", list(so_map.keys()))
                    sel_p = st.selectbox("Product", list(p_map.keys()))
                    qty = st.number_input("Return Quantity", min_value=1, value=1)
                    reason = st.text_input("Reason", value="Customer return")
                    if st.form_submit_button("Create RMA", type="primary"):
                        try:
                            rma = client.post(
                                "/commerce/rma",
                                json={
                                    "sales_order_id": so_map[sel_so],
                                    "product_id": p_map[sel_p],
                                    "quantity": int(qty),
                                    "reason": reason,
                                },
                            )
                            st.success(f"RMA {rma['rma_number']} created.")
                            st.rerun()
                        except APIClientError as exc:
                            st.error(exc.message)
