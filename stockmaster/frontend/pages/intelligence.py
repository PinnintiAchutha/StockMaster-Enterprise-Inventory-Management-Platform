"""Supply Chain Intelligence Workbench page for Streamlit."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from stockmaster.frontend.api_client import StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_intelligence_page(client: StockMasterAPIClient) -> None:
    """Render ABC/XYZ matrix, EOQ/ROP optimizer, aging risk, and barcode label generator."""
    render_page_header(
        "Supply Chain Intelligence & Optimization",
        "ABC/XYZ Pareto matrix, EOQ/ROP calculator, inventory aging, and Code128 barcode labels",
    )

    tabs = st.tabs(["ABC/XYZ Matrix", "EOQ & Reorder Optimizer", "Inventory Aging", "Barcode Labels"])

    with tabs[0]:
        lookback = st.slider("Analysis Lookback Window (Days)", 30, 365, 90)
        abc = client.get("/intelligence/abc-xyz", params={"lookback_days": lookback})
        items = abc.get("items", [])
        if items:
            df = pd.DataFrame(items)
            fig = px.bar(
                df.groupby("combined_class", as_index=False)["on_hand_value"].sum(),
                x="combined_class",
                y="on_hand_value",
                title="Inventory Value by ABC/XYZ Segment",
                color="combined_class",
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No product data available for ABC/XYZ analysis.")

    with tabs[1]:
        products = client.get("/products", params={"page": 1, "page_size": 200}).get("items", [])
        if products:
            p_map = {f"{p['sku']} - {p['name']}": p["id"] for p in products}
            c1, c2, c3 = st.columns(3)
            sel_p = c1.selectbox("Product", list(p_map.keys()))
            annual_d = c2.number_input("Estimated Annual Demand", min_value=10.0, value=600.0)
            ord_cost = c3.number_input("Ordering Cost ($)", min_value=1.0, value=50.0)
            eoq = client.get(
                f"/intelligence/eoq/{p_map[sel_p]}",
                params={"annual_demand": annual_d, "ordering_cost": ord_cost},
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Optimal EOQ", f"{eoq['optimal_eoq']} units")
            m2.metric("Safety Stock", f"{eoq['safety_stock']} units")
            m3.metric("Recommended ROP", f"{eoq['recommended_rop']} units")
            m4.metric("Total Annual Cost", f"${eoq['total_annual_cost']:,.2f}")

    with tabs[2]:
        aging = client.get("/intelligence/aging")
        buckets = aging.get("buckets", [])
        if buckets:
            st.plotly_chart(
                px.bar(pd.DataFrame(buckets), x="bucket", y="total_value", title="Aged Inventory Value ($)"),
                use_container_width=True,
            )
            st.dataframe(pd.DataFrame(aging.get("items", [])), use_container_width=True, hide_index=True)

    with tabs[3]:
        if st.button("Generate Printable Barcode Label Sheet (PDF)", type="primary"):
            pdf_bytes = client.get("/intelligence/barcode-labels/pdf")
            st.download_button(
                "Download Barcode Labels PDF",
                data=pdf_bytes,
                file_name="stockmaster_barcode_labels.pdf",
                mime="application/pdf",
            )
