"""Warehouse management, capacity utilization, and inter-warehouse transfers page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.components.charts import build_warehouse_utilization_chart
from stockmaster.frontend.styles import render_page_header


def render_warehouses_page(client: StockMasterAPIClient) -> None:
    """Render warehouse directory, utilization analytics, and stock transfers."""
    render_page_header(
        "Warehouse & Transfer Management",
        "Monitor warehouse capacity utilization and manage inter-warehouse stock transfers",
    )

    tabs = st.tabs(["Warehouses & Utilization", "Stock Transfers", "New Transfer"])

    with tabs[0]:
        util = client.get("/warehouses/utilization") or []
        if util:
            st.plotly_chart(build_warehouse_utilization_chart(util), use_container_width=True)
            st.dataframe(pd.DataFrame(util), use_container_width=True, hide_index=True)

    with tabs[1]:
        trfs = client.get("/inventory/transfers", params={"page": 1, "page_size": 100}).get("items", [])
        if trfs:
            st.dataframe(
                pd.DataFrame(trfs)[
                    ["id", "transfer_number", "source_warehouse_id", "destination_warehouse_id", "status", "created_at"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            actionable = [t for t in trfs if t["status"] in {"pending", "approved"}]
            if actionable:
                trf_map = {f"{t['transfer_number']} ({t['status']})": t for t in actionable}
                sel_t = trf_map[st.selectbox("Select Transfer", list(trf_map.keys()))]
                c1, c2 = st.columns(2)
                if sel_t["status"] == "pending" and c1.button("Approve Transfer", type="primary"):
                    client.post(f"/inventory/transfers/{sel_t['id']}/approve")
                    st.rerun()
                if sel_t["status"] == "approved" and c2.button("Complete Transfer", type="primary"):
                    client.post(f"/inventory/transfers/{sel_t['id']}/complete")
                    st.rerun()
        else:
            st.info("No stock transfers found.")

    with tabs[2]:
        warehouses = client.get("/warehouses") or []
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        if len(warehouses) >= 2 and products:
            with st.form("trf_form"):
                w_map = {w["name"]: w["id"] for w in warehouses}
                p_map = {f"{p['sku']} - {p['name']}": p["id"] for p in products}
                src = st.selectbox("Source Warehouse", list(w_map.keys()), index=0)
                dst = st.selectbox("Destination Warehouse", list(w_map.keys()), index=1)
                prod = st.selectbox("Product", list(p_map.keys()))
                qty = st.number_input("Quantity", min_value=1, value=5)
                if st.form_submit_button("Request Transfer", type="primary"):
                    try:
                        res = client.post(
                            "/inventory/transfers",
                            json={
                                "source_warehouse_id": w_map[src],
                                "destination_warehouse_id": w_map[dst],
                                "items": [{"product_id": p_map[prod], "quantity": int(qty)}],
                            },
                        )
                        st.success(f"Transfer {res['transfer_number']} created!")
                    except APIClientError as exc:
                        st.error(exc.message)
        else:
            st.info("At least two warehouses and one product are required to create a transfer.")
