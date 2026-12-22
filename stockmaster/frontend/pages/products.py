"""Product management page with search, creation, SKU generation, and CSV/Excel import."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_products_page(client: StockMasterAPIClient) -> None:
    """Render the product catalog management page."""
    render_page_header(
        "Product Catalog Management",
        "Manage SKUs, pricing, tax rates, reorder thresholds, barcodes, and bulk imports",
    )

    tab_list, tab_add, tab_io = st.tabs(["Product Catalog", "Add Product", "Bulk Import / Export"])

    with tab_list:
        s1, s2, s3 = st.columns([2, 1, 1])
        with s1:
            search_q = st.text_input("Search by SKU, Name, or Barcode", placeholder="Search...")
        with s2:
            categories = client.get("/categories") or []
            cat_map = {"All": None} | {c["name"]: c["id"] for c in categories}
            cat_choice = st.selectbox("Category", list(cat_map.keys()))
        with s3:
            brands = client.get("/brands") or []
            brand_map = {"All": None} | {b["name"]: b["id"] for b in brands}
            brand_choice = st.selectbox("Brand", list(brand_map.keys()))

        res = client.get(
            "/products",
            params={
                "page": 1,
                "page_size": 100,
                "query": search_q or None,
                "category_id": cat_map[cat_choice],
                "brand_id": brand_map[brand_choice],
            },
        )
        items = res.get("items", [])
        st.caption(f"Showing {len(items)} of {res.get('total', 0)} products")
        if items:
            df = pd.DataFrame(items)[
                [
                    "id",
                    "sku",
                    "name",
                    "purchase_price",
                    "selling_price",
                    "min_stock",
                    "reorder_level",
                    "status",
                ]
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No products match the current filter.")

    with tab_add:
        if st.button("Generate Unique SKU"):
            sku_res = client.get("/products/generate-sku", params={"prefix": "SM"})
            st.session_state["generated_sku"] = sku_res["sku"]

        with st.form("add_product_form"):
            c1, c2 = st.columns(2)
            sku = c1.text_input("SKU *", value=st.session_state.get("generated_sku", ""))
            name = c2.text_input("Product Name *")
            c3, c4 = st.columns(2)
            p_price = c3.number_input("Purchase Price", min_value=0.0, value=10.0, step=1.0)
            s_price = c4.number_input("Selling Price", min_value=0.0, value=20.0, step=1.0)
            c5, c6, c7 = st.columns(3)
            min_stock = c5.number_input("Min Stock", min_value=0, value=10)
            reorder_lvl = c6.number_input("Reorder Level", min_value=0, value=20)
            max_stock = c7.number_input("Max Stock", min_value=1, value=1000)
            submitted = st.form_submit_button("Create Product", type="primary")

        if submitted:
            try:
                created = client.post(
                    "/products",
                    json={
                        "sku": sku,
                        "name": name,
                        "purchase_price": str(p_price),
                        "selling_price": str(s_price),
                        "min_stock": int(min_stock),
                        "reorder_level": int(reorder_lvl),
                        "max_stock": int(max_stock),
                    },
                )
                st.success(f"Product '{created['sku']}' created successfully.")
            except APIClientError as exc:
                st.error(f"Error creating product: {exc.message}")

    with tab_io:
        st.subheader("Export Catalog")
        if st.button("Prepare CSV Export"):
            csv_bytes = client.get("/products/export/csv")
            st.download_button(
                "Download products.csv",
                data=csv_bytes,
                file_name="stockmaster_products.csv",
                mime="text/csv",
            )

        st.divider()
        st.subheader("Import Products (CSV / XLSX)")
        uploaded = st.file_uploader("Upload CSV or Excel file", type=["csv", "xlsx"])
        if uploaded is not None and st.button("Run Import", type="primary"):
            try:
                summary = client.post(
                    "/products/import",
                    files={"file": (uploaded.name, uploaded.getvalue(), uploaded.type or "text/csv")},
                )
                st.success(
                    f"Processed {summary['total_rows']} rows: "
                    f"{summary['created_count']} created, {summary['updated_count']} updated, "
                    f"{summary['failed_count']} failed."
                )
                if summary.get("errors"):
                    st.warning("\n".join(summary["errors"]))
            except APIClientError as exc:
                st.error(f"Import failed: {exc.message}")
