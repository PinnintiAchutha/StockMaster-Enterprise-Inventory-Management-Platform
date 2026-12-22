"""Purchase Orders, Goods Receiving, and Supplier Management page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_purchases_page(client: StockMasterAPIClient) -> None:
    """Render procurement, PO receiving, and supplier management."""
    render_page_header(
        "Procurement & Purchase Orders",
        "Manage suppliers, create purchase orders, receive goods into stock, and track payments",
    )

    tabs = st.tabs(["Purchase Orders", "Create PO", "Suppliers"])

    with tabs[0]:
        pos = client.get("/purchases/orders", params={"page": 1, "page_size": 100}).get("items", [])
        if pos:
            df = pd.DataFrame(pos)[
                ["id", "po_number", "supplier_id", "warehouse_id", "status", "order_date", "total_amount", "amount_paid"]
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)

            open_pos = [p for p in pos if p["status"] not in {"received", "cancelled"}]
            if open_pos:
                st.subheader("Receive Goods for Open PO")
                po_map = {f"{p['po_number']} (${p['total_amount']})": p for p in open_pos}
                sel_po_label = st.selectbox("Select Purchase Order", list(po_map.keys()))
                sel_po = po_map[sel_po_label]
                if st.button("Receive All Remaining Items", type="primary"):
                    items_payload = [
                        {
                            "purchase_item_id": item["id"],
                            "quantity_received": item["quantity_ordered"] - item["quantity_received"],
                        }
                        for item in sel_po["items"]
                        if item["quantity_ordered"] > item["quantity_received"]
                    ]
                    if items_payload:
                        try:
                            grn = client.post(
                                f"/purchases/orders/{sel_po['id']}/receive",
                                json={"items": items_payload, "notes": "Received via Enterprise UI"},
                            )
                            st.success(f"Goods Receipt {grn['receipt_number']} recorded!")
                            st.rerun()
                        except APIClientError as exc:
                            st.error(exc.message)
        else:
            st.info("No purchase orders found.")

    with tabs[1]:
        suppliers = client.get("/suppliers", params={"page": 1, "page_size": 100}).get("items", [])
        warehouses = client.get("/warehouses") or []
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        if suppliers and warehouses and products:
            with st.form("create_po_form"):
                sup_map = {f"{s['code']} - {s['name']}": s["id"] for s in suppliers}
                wh_map = {w["name"]: w["id"] for w in warehouses}
                prod_map = {f"{p['sku']} - {p['name']}": p for p in products}
                sel_sup = st.selectbox("Supplier", list(sup_map.keys()))
                sel_wh = st.selectbox("Receiving Warehouse", list(wh_map.keys()))
                sel_prod = st.selectbox("Product", list(prod_map.keys()))
                qty = st.number_input("Quantity", min_value=1, value=20)
                unit_cost = st.number_input(
                    "Unit Cost",
                    min_value=0.0,
                    value=float(prod_map[sel_prod]["purchase_price"]),
                )
                notes = st.text_input("Order Notes")
                if st.form_submit_button("Submit Purchase Order", type="primary"):
                    try:
                        po = client.post(
                            "/purchases/orders",
                            json={
                                "supplier_id": sup_map[sel_sup],
                                "warehouse_id": wh_map[sel_wh],
                                "notes": notes or None,
                                "items": [
                                    {
                                        "product_id": prod_map[sel_prod]["id"],
                                        "quantity_ordered": int(qty),
                                        "unit_cost": str(unit_cost),
                                    }
                                ],
                            },
                        )
                        st.success(f"Purchase Order {po['po_number']} created!")
                    except APIClientError as exc:
                        st.error(exc.message)

    with tabs[2]:
        sups = client.get("/suppliers", params={"page": 1, "page_size": 100}).get("items", [])
        if sups:
            st.dataframe(pd.DataFrame(sups), use_container_width=True, hide_index=True)
        with st.expander("Register New Supplier"), st.form("add_sup_form"):
                code = st.text_input("Supplier Code *")
                name = st.text_input("Supplier Name *")
                email = st.text_input("Email")
                phone = st.text_input("Phone")
                if st.form_submit_button("Save Supplier"):
                    try:
                        client.post(
                            "/suppliers",
                            json={"code": code, "name": name, "email": email or None, "phone": phone or None},
                        )
                        st.success("Supplier registered.")
                        st.rerun()
                    except APIClientError as exc:
                        st.error(exc.message)
