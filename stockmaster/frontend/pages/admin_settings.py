"""Administration, User/RBAC Management, Audit Logs, Settings, and Backups page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from stockmaster.frontend.api_client import APIClientError, StockMasterAPIClient
from stockmaster.frontend.styles import render_page_header


def render_admin_page(client: StockMasterAPIClient) -> None:
    """Render enterprise administration, security logs, settings, and backups."""
    render_page_header(
        "System Administration & Security",
        "Manage users, RBAC roles, branches, audit trails, login history, settings, and backups",
    )

    tabs = st.tabs(["Users & Roles", "Audit Logs", "Login History", "System Settings", "Backups"])

    with tabs[0]:
        users = client.get("/users", params={"page": 1, "page_size": 100}).get("items", [])
        if users:
            st.dataframe(
                pd.DataFrame(users)[
                    ["id", "username", "full_name", "email", "role_id", "is_active", "failed_login_attempts", "last_login_at"]
                ],
                use_container_width=True,
                hide_index=True,
            )
        roles = client.get("/roles") or []
        with st.expander("Create New User"):
            if roles:
                with st.form("create_user_form"):
                    r_map = {r["display_name"]: r["id"] for r in roles}
                    username = st.text_input("Username *")
                    email = st.text_input("Email *")
                    full_name = st.text_input("Full Name *")
                    password = st.text_input("Password *", type="password")
                    sel_role = st.selectbox("Role", list(r_map.keys()))
                    if st.form_submit_button("Create User", type="primary"):
                        try:
                            client.post(
                                "/users",
                                json={
                                    "username": username,
                                    "email": email,
                                    "full_name": full_name,
                                    "password": password,
                                    "role_id": r_map[sel_role],
                                },
                            )
                            st.success(f"User '{username}' created!")
                            st.rerun()
                        except APIClientError as exc:
                            st.error(exc.message)

    with tabs[1]:
        logs = client.get("/admin/audit-logs", params={"page": 1, "page_size": 100}).get("items", [])
        if logs:
            st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
        else:
            st.info("No audit logs recorded yet.")

    with tabs[2]:
        logins = client.get("/admin/login-history", params={"page": 1, "page_size": 100}).get("items", [])
        if logins:
            st.dataframe(pd.DataFrame(logins), use_container_width=True, hide_index=True)

    with tabs[3]:
        settings = client.get("/admin/settings") or []
        if settings:
            st.dataframe(pd.DataFrame(settings), use_container_width=True, hide_index=True)

    with tabs[4]:
        if st.button("Create Database Backup Now", type="primary"):
            try:
                res = client.post("/admin/backups")
                st.success(f"Backup created: {res['filename']} ({res['size_bytes']} bytes)")
            except APIClientError as exc:
                st.error(exc.message)
        backups = client.get("/admin/backups") or []
        if backups:
            st.dataframe(pd.DataFrame(backups), use_container_width=True, hide_index=True)
