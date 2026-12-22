"""Advanced Warehouse UI: Barcode Scanner, BOM Kitting, Dock Scheduling, Consignment & Drop-Ship."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_warehouse_advanced_page(client: StockMasterAPIClient) -> None:
    """Render barcode scanner, BOM kitting, dock scheduling, consignment, and drop-ship UI."""
    render_page_header(
        "Advanced Warehouse & Commerce Operations",
        "Barcode scan sessions, BOM kitting, dock appointments, consignment stock, and drop-shipping",
    )

    tabs = st.tabs(["Barcode Scanner", "Dock Appointments", "Consignment Stock", "Drop-Ship Orders"])

    with tabs[0]:
        warehouses = client.get("/warehouses") or []
        if warehouses:
            w_map = {w["name"]: w["id"] for w in warehouses}
            sel_w = st.selectbox("Warehouse", list(w_map.keys()), key="scan_wh")
            wf = st.selectbox("Workflow", ["receiving", "picking", "cycle_count"])
            if st.button("Start Scan Session", type="primary"):
                sess = client.post(
                    "/scanner/sessions",
                    json={"workflow_type": wf, "warehouse_id": w_map[sel_w]},
                )
                st.session_state["active_scan_session"] = sess["id"]
                st.success(f"Opened scan session {sess['session_code']}")

            if "active_scan_session" in st.session_state:
                sid = st.session_state["active_scan_session"]
                with st.form("scan_event_form"):
                    bc = st.text_input("Scan Barcode or SKU")
                    qty = st.number_input("Quantity", min_value=1, value=1)
                    if st.form_submit_button("Record Scan"):
                        try:
                            ev = client.post(
                                f"/scanner/sessions/{sid}/scan",
                                json={"barcode_value": bc, "quantity": int(qty)},
                            )
                            st.info(f"Matched: {ev['matched']} (Product ID: {ev['product_id']})")
                        except APIClientError as exc:
                            st.error(exc.message)

    with tabs[1]:
        docks = client.get("/operations/docks") or []
        if docks:
            st.dataframe(pd.DataFrame(docks), use_container_width=True, hide_index=True)
        else:
            st.info("No dock appointments scheduled.")

    with tabs[2]:
        csgs = client.get("/enterprise/consignment") or []
        if csgs:
            st.dataframe(pd.DataFrame(csgs), use_container_width=True, hide_index=True)
        else:
            st.info("No consignment stock records.")

    with tabs[3]:
        ds_list = client.get("/enterprise/dropship") or []
        if ds_list:
            st.dataframe(pd.DataFrame(ds_list), use_container_width=True, hide_index=True)
        else:
            st.info("No drop-ship orders.")
