"""Main entrypoint for BUSINESS SALES & PERFORMANCE ANALYTICS Streamlit application."""

from __future__ import annotations

import streamlit as st

from config.settings import get_app_config
from utils.filters import render_global_filters
from utils.helpers import inject_dashboard_css, render_sidebar_status

APP_CFG = get_app_config()

st.set_page_config(
    page_title=APP_CFG.app_title,
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_dashboard_css()
render_sidebar_status()

# Store validated global filter in session_state so all 7 pages stay synchronized
st.session_state["active_filter"] = render_global_filters()

pages = [
    st.Page("pages/executive_overview.py", title="Executive Overview", icon=":material/dashboard:", default=True),
    st.Page("pages/sales_analytics.py", title="Sales Analytics", icon=":material/trending_up:"),
    st.Page("pages/product_analytics.py", title="Product Analytics", icon=":material/inventory_2:"),
    st.Page("pages/customer_analytics.py", title="Customer Analytics", icon=":material/groups:"),
    st.Page("pages/regional_analytics.py", title="Regional Analytics", icon=":material/public:"),
    st.Page("pages/order_payment_analytics.py", title="Order & Payment Analytics", icon=":material/payments:"),
    st.Page("pages/reports.py", title="Reports & Downloads", icon=":material/download:"),
]

navigation = st.navigation(pages)
navigation.run()
