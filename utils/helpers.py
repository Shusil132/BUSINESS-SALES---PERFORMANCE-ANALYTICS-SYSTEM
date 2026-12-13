"""Shared Streamlit UI styling, KPI cards, formatting, and cached data loaders."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from analytics.data_extraction import (
    AnalyticsFilter,
    fetch_filter_options,
    fetch_order_lines,
    fetch_orders_summary,
    fetch_payment_audit_view,
    fetch_raw_table,
)
from config.settings import ThemePalette, get_app_config
from database.connection import DatabaseConnectionError, test_connection

PALETTE = ThemePalette()


def inject_dashboard_css() -> None:
    """Inject consistent, minimal, clean BI dashboard styling."""
    st.markdown(
        f"""
        <style>
            .stApp {{
                background-color: {PALETTE.background};
                color: {PALETTE.text_primary};
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            }}
            [data-testid="stSidebar"] {{
                background-color: {PALETTE.primary};
                color: #FFFFFF;
            }}
            [data-testid="stSidebar"] * {{
                color: #F8FAFC;
            }}
            [data-testid="stSidebar"] .stSelectbox label,
            [data-testid="stSidebar"] .stMultiSelect label,
            [data-testid="stSidebar"] .stDateInput label {{
                color: #CBD5E1 !important;
                font-weight: 600;
                font-size: 0.84rem;
            }}
            [data-testid="stSidebar"] input,
            [data-testid="stSidebar"] [data-baseweb="select"] * {{
                color: #0F172A !important;
            }}
            .bi-header {{
                background: {PALETTE.card};
                border: 1px solid {PALETTE.border};
                border-left: 5px solid {PALETTE.primary};
                border-radius: 10px;
                padding: 1rem 1.25rem;
                margin-bottom: 1rem;
            }}
            .bi-header h1 {{
                margin: 0;
                font-size: 1.55rem;
                color: {PALETTE.primary};
                font-weight: 700;
            }}
            .bi-header p {{
                margin: 0.25rem 0 0 0;
                color: {PALETTE.text_muted};
                font-size: 0.92rem;
            }}
            .kpi-card {{
                background: {PALETTE.card};
                border: 1px solid {PALETTE.border};
                border-top: 3px solid {PALETTE.secondary};
                border-radius: 10px;
                padding: 0.85rem 1rem;
                box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
                margin-bottom: 0.75rem;
            }}
            .kpi-label {{
                font-size: 0.78rem;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.04em;
                color: {PALETTE.text_muted};
                margin-bottom: 0.25rem;
            }}
            .kpi-value {{
                font-size: 1.48rem;
                font-weight: 700;
                color: {PALETTE.primary};
                line-height: 1.2;
            }}
            .kpi-delta-pos {{
                font-size: 0.80rem;
                font-weight: 600;
                color: {PALETTE.positive};
                margin-top: 0.25rem;
            }}
            .kpi-delta-neg {{
                font-size: 0.80rem;
                font-weight: 600;
                color: {PALETTE.negative};
                margin-top: 0.25rem;
            }}
            .kpi-delta-neutral {{
                font-size: 0.80rem;
                color: {PALETTE.text_muted};
                margin-top: 0.25rem;
            }}
            .insight-card {{
                background: {PALETTE.card};
                border: 1px solid {PALETTE.border};
                border-left: 4px solid {PALETTE.accent};
                border-radius: 8px;
                padding: 0.8rem 1rem;
                margin-bottom: 0.65rem;
            }}
            .insight-card.positive {{ border-left-color: {PALETTE.positive}; }}
            .insight-card.negative {{ border-left-color: {PALETTE.negative}; }}
            .insight-card.warning  {{ border-left-color: {PALETTE.warning}; }}
            .insight-title {{
                font-weight: 700;
                color: {PALETTE.primary};
                font-size: 0.94rem;
                margin-bottom: 0.2rem;
            }}
            .insight-body {{
                color: {PALETTE.text_primary};
                font-size: 0.87rem;
                margin-bottom: 0.2rem;
            }}
            .insight-rec {{
                color: {PALETTE.text_muted};
                font-size: 0.83rem;
                font-style: italic;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str) -> None:
    """Render a consistent clean page header banner."""
    st.markdown(
        f"""
        <div class="bi-header">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta_text: str | None = None,
    delta_sentiment: str = "neutral",
) -> None:
    """Render a rounded white KPI card matching the BI design system."""
    delta_cls = {
        "positive": "kpi-delta-pos",
        "negative": "kpi-delta-neg",
    }.get(delta_sentiment, "kpi-delta-neutral")
    delta_html = f'<div class="{delta_cls}">{delta_text}</div>' if delta_text else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def format_currency(amount: float) -> str:
    return f"${amount:,.2f}"


def format_pct(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{value:+.2f}%"


@st.cache_data(ttl=600, show_spinner=False)
def cached_filter_options() -> dict[str, Any]:
    return fetch_filter_options()


@st.cache_data(ttl=600, show_spinner=False)
def cached_order_lines(filters: AnalyticsFilter) -> pd.DataFrame:
    return fetch_order_lines(filters)


@st.cache_data(ttl=600, show_spinner=False)
def cached_orders_summary(filters: AnalyticsFilter) -> pd.DataFrame:
    return fetch_orders_summary(filters)


@st.cache_data(ttl=600, show_spinner=False)
def cached_payment_audit(filters: AnalyticsFilter) -> pd.DataFrame:
    return fetch_payment_audit_view(filters)


@st.cache_data(ttl=600, show_spinner=False)
def cached_raw_table(table_name: str) -> pd.DataFrame:
    return fetch_raw_table(table_name)


def load_safe_dashboard_data(filters: AnalyticsFilter) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """Safely load filtered order lines and order summaries without leaking DB errors."""
    try:
        with st.spinner("Loading live analytics from PostgreSQL..."):
            lines_df = cached_order_lines(filters)
            orders_df = cached_orders_summary(filters)
        return lines_df, orders_df
    except DatabaseConnectionError as exc:
        st.error(f"Database Connection Error: {exc}")
        return None
    except Exception:
        st.error("An unexpected error occurred while loading analytics data. Please verify PostgreSQL status and retry.")
        return None


def render_sidebar_status() -> None:
    """Render sanitized DB health status and cache refresh button in the sidebar."""
    app_cfg = get_app_config()
    st.sidebar.markdown(f"### {app_cfg.app_title}")
    ok, _ = test_connection(readonly=True)
    if ok:
        st.sidebar.success("PostgreSQL 18: Connected (Read-Only)")
    else:
        st.sidebar.error("PostgreSQL 18: Disconnected")

    if st.sidebar.button("Refresh Live Data", width="stretch"):
        st.cache_data.clear()
        st.rerun()
