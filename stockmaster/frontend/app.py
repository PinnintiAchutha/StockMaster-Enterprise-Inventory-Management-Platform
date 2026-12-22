"""Main Streamlit application entry point for StockMaster Enterprise."""

from __future__ import annotations

import streamlit as st

from stockmaster.frontend.api_client import StockMasterAPIClient
from stockmaster.frontend.pages.admin_settings import render_admin_page
from stockmaster.frontend.pages.analytics_reports import render_analytics_reports_page
from stockmaster.frontend.pages.dashboard import render_dashboard_page
from stockmaster.frontend.pages.enterprise_ops import render_enterprise_ops_page
from stockmaster.frontend.pages.fulfillment_hub import render_fulfillment_hub_page
from stockmaster.frontend.pages.intelligence import render_intelligence_page
from stockmaster.frontend.pages.inventory import render_inventory_page
from stockmaster.frontend.pages.login import render_login_page
from stockmaster.frontend.pages.products import render_products_page
from stockmaster.frontend.pages.purchases import render_purchases_page
from stockmaster.frontend.pages.quality_and_commissions import render_quality_commissions_page
from stockmaster.frontend.pages.risk_and_audits import render_risk_and_audits_page
from stockmaster.frontend.pages.sales import render_sales_page
from stockmaster.frontend.pages.warehouse_advanced import render_warehouse_advanced_page
from stockmaster.frontend.pages.warehouses import render_warehouses_page
from stockmaster.frontend.styles import inject_styles

st.set_page_config(
    page_title="StockMaster Enterprise Inventory Platform",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    """Run the StockMaster Streamlit dashboard."""
    inject_styles()

    if "access_token" not in st.session_state:
        render_login_page()
        return

    client = StockMasterAPIClient(token=st.session_state["access_token"])
    user = st.session_state.get("user", {})

    with st.sidebar:
        st.title("📦 StockMaster")
        st.caption(f"Signed in as **{user.get('full_name', 'User')}**")
        st.caption(f"Role: `{user.get('role_name', 'employee')}`")
        st.divider()

        nav = st.radio(
            "Navigation",
            [
                "Dashboard",
                "Products",
                "Inventory & Batches",
                "Purchases & Suppliers",
                "Sales & Invoices",
                "Fulfillment & RMA",
                "Warehouses & Transfers",
                "Scanner, Docks & Consignment",
                "Analytics & Reports",
                "Supply Chain Intelligence",
                "Risk, Audits & Budgets",
                "Enterprise Governance",
                "Administration",
            ],
        )

        st.divider()
        if st.button("Sign Out", use_container_width=True):
            st.session_state.clear()
            st.rerun()

    page_map = {
        "Dashboard": render_dashboard_page,
        "Products": render_products_page,
        "Inventory & Batches": render_inventory_page,
        "Purchases & Suppliers": render_purchases_page,
        "Sales & Invoices": render_sales_page,
        "Fulfillment & RMA": render_fulfillment_hub_page,
        "Warehouses & Transfers": render_warehouses_page,
        "Scanner, Docks & Consignment": render_warehouse_advanced_page,
        "Analytics & Reports": render_analytics_reports_page,
        "Supply Chain Intelligence": render_intelligence_page,
        "Risk, Audits & Budgets": render_risk_and_audits_page,
        "QC, Commissions & Landed Cost": render_quality_commissions_page,
        "Enterprise Governance": render_enterprise_ops_page,
        "Administration": render_admin_page,
    }
    page_map[nav](client)


if __name__ == "__main__":
    main()
