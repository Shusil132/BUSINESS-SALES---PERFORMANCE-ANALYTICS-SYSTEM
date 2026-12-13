"""Page 5: Regional Analytics — Regional revenue, profit, orders, top cities, trends, and geo map."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from analytics.regional_analysis import analyze_regional_performance, analyze_top_cities
from analytics.visualizations import PALETTE, apply_plotly_theme
from utils.charts import build_city_geo_map_plotly, build_regional_performance_plotly
from utils.filters import get_active_filter
from utils.helpers import (
    format_currency,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Regional Analytics dashboard page."""
    render_page_header(
        "Regional Analytics",
        "Regional revenue, profitability, order trends, city performance, and geographic footprint.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, _ = loaded

    if lines_df.empty:
        st.info("No regional sales match the selected filters.")
        return

    regional_df = analyze_regional_performance(lines_df)
    cities_df = analyze_top_cities(lines_df, top_n=20)

    top_reg = regional_df.iloc[0]
    low_reg = regional_df.iloc[-1]
    top_city = cities_df.iloc[0] if not cities_df.empty else None

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Leading Region",
            str(top_reg["region"]),
            f"Revenue: {format_currency(float(top_reg['realized_revenue']))} ({top_reg['revenue_share_pct']:.1f}%)",
            "positive",
        )
    with c2:
        render_kpi_card(
            "Top Region Profit",
            format_currency(float(top_reg["realized_profit"])),
            f"Margin: {top_reg['profit_margin_pct']:.2f}%",
        )
    with c3:
        render_kpi_card(
            "Top Performing City",
            str(top_city["city"]) if top_city is not None else "N/A",
            f"Revenue: {format_currency(float(top_city['realized_revenue']))}" if top_city is not None else "",
        )
    with c4:
        render_kpi_card(
            "Lowest Volume Region",
            str(low_reg["region"]),
            f"Revenue: {format_currency(float(low_reg['realized_revenue']))} ({low_reg['revenue_share_pct']:.1f}%)",
            "neutral",
        )

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(build_regional_performance_plotly(regional_df), width="stretch")
    with col2:
        if not cities_df.empty:
            st.plotly_chart(build_city_geo_map_plotly(cities_df), width="stretch")

    # Regional monthly order & revenue trend
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if not completed.empty:
        reg_trend = (
            completed.groupby(["year_month", "shipping_region"], as_index=False)
            .agg(realized_revenue=("line_net_revenue", "sum"), completed_orders=("order_id", "nunique"))
            .sort_values("year_month")
        )
        col_t1, col_t2 = st.columns(2)
        with col_t1:
            fig_rev_trend = px.line(
                reg_trend,
                x="year_month",
                y="realized_revenue",
                color="shipping_region",
                labels={"year_month": "Month", "realized_revenue": "Revenue ($)", "shipping_region": "Region"},
            )
            fig_rev_trend.update_yaxes(tickprefix="$", separatethousands=True)
            st.plotly_chart(apply_plotly_theme(fig_rev_trend, "Monthly Revenue Trend by Region"), width="stretch")
        with col_t2:
            fig_ord_trend = px.line(
                reg_trend,
                x="year_month",
                y="completed_orders",
                color="shipping_region",
                labels={"year_month": "Month", "completed_orders": "Completed Orders", "shipping_region": "Region"},
            )
            st.plotly_chart(apply_plotly_theme(fig_ord_trend, "Monthly Order Volume Trend by Region"), width="stretch")

    tab_reg, tab_city = st.tabs(["Regional Comparison Table", "Top Performing Cities"])
    with tab_reg:
        st.dataframe(regional_df, width="stretch", hide_index=True)
    with tab_city:
        st.dataframe(cities_df, width="stretch", hide_index=True)


render()
