"""Enterprise login page for StockMaster."""

from __future__ import annotations

import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_login_page() -> None:
    """Render the StockMaster authentication screen."""
    render_page_header(
        "StockMaster Enterprise",
        "Offline-First Inventory, Warehouse, Procurement & Analytics Platform",
    )

    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        st.subheader("Sign In")
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="admin")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

        if submitted:
            if not username or not password:
                st.error("Please enter both username and password.")
                return
            client = StockMasterAPIClient()
            try:
                data = client.post("/auth/login", json={"username": username, "password": password})
                st.session_state["access_token"] = data["access_token"]
                st.session_state["refresh_token"] = data["refresh_token"]
                st.session_state["user"] = data["user"]
                st.success(f"Welcome back, {data['user']['full_name']}!")
                st.rerun()
            except APIClientError as exc:
                st.error(f"Login failed: {exc.message}")
            except Exception as exc:
                st.error(f"Unable to reach StockMaster API backend: {exc}")

        st.info("Default local administrator: `admin` / `Admin@12345`")
