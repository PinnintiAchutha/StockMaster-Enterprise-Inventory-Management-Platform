"""Enterprise CSS styling and UI helper components for Streamlit."""

from __future__ import annotations

import streamlit as st

ENTERPRISE_CSS = """
<style>
    .main {
        background-color: #f5f7fb;
    }
    .stMetric {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 14px 18px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
    }
    .stockmaster-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
        color: #ffffff;
        padding: 18px 24px;
        border-radius: 12px;
        margin-bottom: 20px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.12);
    }
    .stockmaster-header h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 700;
        letter-spacing: -0.02em;
    }
    .stockmaster-header p {
        margin: 4px 0 0 0;
        color: #cbd5e1;
        font-size: 0.9rem;
    }
    .badge-ok {
        background-color: #dcfce7;
        color: #166534;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .badge-warn {
        background-color: #fef9c3;
        color: #854d0e;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .badge-crit {
        background-color: #fee2e2;
        color: #991b1b;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 0.78rem;
        font-weight: 600;
    }
</style>
"""


def inject_styles() -> None:
    """Inject enterprise CSS into the active Streamlit page."""
    st.markdown(ENTERPRISE_CSS, unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str) -> None:
    """Render a consistent enterprise page banner."""
    st.markdown(
        f"""
        <div class="stockmaster-header">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
