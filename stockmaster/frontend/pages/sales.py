"""Sales Orders, Dispatch, Invoices, Returns, and Customer Management page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_sales_page(client: StockMasterAPIClient) -> None:
    """Render sales order management, dispatch, invoicing, and customer directory."""
    render_page_header(
        "Sales Orders, Dispatch & Invoicing",
        "Manage customer orders, stock reservations, dispatches, PDF invoices, and returns",
    )

    tabs = st.tabs(["Sales Orders", "Create Sales Order", "Invoices", "Customers"])

    with tabs[0]:
        sos = client.get("/sales/orders", params={"page": 1, "page_size": 100}).get("items", [])
        if sos:
            df = pd.DataFrame(sos)[
                ["id", "so_number", "customer_id", "warehouse_id", "status", "order_date", "total_amount", "amount_paid"]
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)

            pending_sos = [s for s in sos if s["status"] in {"confirmed", "processing", "partially_dispatched"}]
            if pending_sos:
                st.subheader("Dispatch Open Sales Order")
                so_map = {f"{s['so_number']} (${s['total_amount']})": s for s in pending_sos}
                sel_so = so_map[st.selectbox("Select Sales Order", list(so_map.keys()))]
                carrier = st.text_input("Carrier", value="FedEx")
                if st.button("Dispatch All Remaining Items", type="primary"):
                    items_payload = [
                        {
                            "sales_item_id": item["id"],
                            "quantity_dispatched": item["quantity_ordered"] - item["quantity_dispatched"],
                        }
                        for item in sel_so["items"]
                        if item["quantity_ordered"] > item["quantity_dispatched"]
                    ]
                    if items_payload:
                        try:
                            dsp = client.post(
                                f"/sales/orders/{sel_so['id']}/dispatch",
                                json={"items": items_payload, "carrier": carrier},
                            )
                            st.success(f"Dispatched ({dsp['dispatch_number']})!")
                            st.rerun()
                        except APIClientError as exc:
                            st.error(exc.message)
        else:
            st.info("No sales orders found.")

    with tabs[1]:
        customers = client.get("/customers", params={"page": 1, "page_size": 100}).get("items", [])
        warehouses = client.get("/warehouses") or []
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        if customers and warehouses and products:
            with st.form("create_so_form"):
                cust_map = {f"{c['code']} - {c['name']}": c["id"] for c in customers}
                wh_map = {w["name"]: w["id"] for w in warehouses}
                prod_map = {f"{p['sku']} - {p['name']}": p for p in products}
                sel_cust = st.selectbox("Customer", list(cust_map.keys()))
                sel_wh = st.selectbox("Fulfillment Warehouse", list(wh_map.keys()))
                sel_prod = st.selectbox("Product", list(prod_map.keys()))
                qty = st.number_input("Quantity", min_value=1, value=5)
                if st.form_submit_button("Create Sales Order", type="primary"):
                    try:
                        so = client.post(
                            "/sales/orders",
                            json={
                                "customer_id": cust_map[sel_cust],
                                "warehouse_id": wh_map[sel_wh],
                                "items": [{"product_id": prod_map[sel_prod]["id"], "quantity_ordered": int(qty)}],
                            },
                        )
                        st.success(f"Sales Order {so['so_number']} created and stock reserved!")
                    except APIClientError as exc:
                        st.error(exc.message)

    with tabs[2]:
        invs = client.get("/invoices", params={"page": 1, "page_size": 100}).get("items", [])
        if invs:
            st.dataframe(
                pd.DataFrame(invs)[
                    ["id", "invoice_number", "invoice_type", "status", "issue_date", "total_amount", "balance_due"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            inv_map = {f"{i['invoice_number']} (${i['total_amount']})": i["id"] for i in invs}
            sel_inv = st.selectbox("Select Invoice for PDF", list(inv_map.keys()))
            if st.button("Generate Invoice PDF"):
                pdf_bytes = client.get(f"/invoices/{inv_map[sel_inv]}/pdf")
                st.download_button(
                    "Download Invoice PDF",
                    data=pdf_bytes,
                    file_name="stockmaster_invoice.pdf",
                    mime="application/pdf",
                )
        else:
            st.info("No invoices generated yet.")

    with tabs[3]:
        custs = client.get("/customers", params={"page": 1, "page_size": 100}).get("items", [])
        if custs:
            st.dataframe(pd.DataFrame(custs), use_container_width=True, hide_index=True)
