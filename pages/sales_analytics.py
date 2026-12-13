"""Page 2: Sales Analytics — Daily, monthly, quarterly, yearly trends, growth, and category/region breakdowns."""

from __future__ import annotations

import streamlit as st

from analytics.kpi_calculations import calculate_executive_kpis, calculate_profitability_by_discount_band
from analytics.regional_analysis import analyze_regional_performance
from analytics.sales_analysis import (
    analyze_daily_sales,
    analyze_monthly_sales,
    analyze_quarterly_sales,
    analyze_sales_by_category,
    analyze_weekday_vs_weekend,
    analyze_yearly_sales,
)
from utils.charts import (
    build_category_performance_plotly,
    build_daily_sales_plotly,
    build_mom_growth_plotly,
    build_monthly_revenue_plotly,
    build_quarterly_sales_plotly,
    build_regional_performance_plotly,
    build_yearly_revenue_profit_plotly,
)
from utils.filters import get_active_filter
from utils.helpers import (
    format_currency,
    format_pct,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Sales Analytics dashboard page."""
    render_page_header(
        "Sales Analytics",
        "Multi-horizon revenue trends (daily, monthly, quarterly, yearly), MoM/YoY growth, and category/regional comparisons.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, _ = loaded

    if lines_df.empty:
        st.info("No sales data found for the active filters.")
        return

    kpis = calculate_executive_kpis(lines_df, filters=filters)
    daily_df = analyze_daily_sales(lines_df)
    monthly_df = analyze_monthly_sales(lines_df)
    quarterly_df = analyze_quarterly_sales(lines_df)
    yearly_df = analyze_yearly_sales(lines_df)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Realized Revenue", format_currency(kpis.total_revenue), f"Gross: {format_currency(kpis.gross_sales)}")
    with c2:
        render_kpi_card("Completed Orders", f"{kpis.completed_orders:,}", f"Avg Daily Revenue: {format_currency(float(daily_df['realized_revenue'].mean()) if not daily_df.empty else 0.0)}")
    with c3:
        latest_mom = monthly_df.iloc[-1]["mom_growth_pct"] if not monthly_df.empty else None
        render_kpi_card(
            "Latest MoM Growth",
            format_pct(float(latest_mom) if latest_mom is not None and str(latest_mom) != "nan" else None),
            monthly_df.iloc[-1]["year_month"] if not monthly_df.empty else "",
            "positive" if (latest_mom is not None and str(latest_mom) != "nan" and float(latest_mom) >= 0) else "negative",
        )
    with c4:
        latest_yoy = yearly_df.iloc[-1]["yoy_growth_pct"] if not yearly_df.empty else None
        render_kpi_card(
            "Latest YoY Growth",
            format_pct(float(latest_yoy) if latest_yoy is not None and str(latest_yoy) != "nan" else None),
            f"Year {int(yearly_df.iloc[-1]['year'])}" if not yearly_df.empty else "",
            "positive" if (latest_yoy is not None and str(latest_yoy) != "nan" and float(latest_yoy) >= 0) else "negative",
        )

    tab_monthly, tab_daily, tab_quarterly, tab_yearly = st.tabs(
        ["Monthly & MoM/YoY", "Daily Trends", "Quarterly Trends", "Yearly Comparison"]
    )

    with tab_monthly:
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(build_monthly_revenue_plotly(monthly_df), width="stretch")
        with col2:
            st.plotly_chart(build_mom_growth_plotly(monthly_df), width="stretch")
        st.dataframe(monthly_df, width="stretch", hide_index=True)

    with tab_daily:
        st.plotly_chart(build_daily_sales_plotly(daily_df), width="stretch")
        st.dataframe(daily_df.sort_values("order_date", ascending=False).head(60), width="stretch", hide_index=True)

    with tab_quarterly:
        st.plotly_chart(build_quarterly_sales_plotly(quarterly_df), width="stretch")
        st.dataframe(quarterly_df, width="stretch", hide_index=True)

    with tab_yearly:
        st.plotly_chart(build_yearly_revenue_profit_plotly(yearly_df), width="stretch")
        st.dataframe(yearly_df, width="stretch", hide_index=True)

    st.subheader("Category, Regional & Temporal Breakdown")
    cat_df = analyze_sales_by_category(lines_df)
    reg_df = analyze_regional_performance(lines_df)
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(build_category_performance_plotly(cat_df), width="stretch")
    with col_b:
        st.plotly_chart(build_regional_performance_plotly(reg_df), width="stretch")

    col_w1, col_w2 = st.columns(2)
    with col_w1:
        st.markdown("**Weekday vs Weekend Performance**")
        st.dataframe(analyze_weekday_vs_weekend(lines_df), width="stretch", hide_index=True)
    with col_w2:
        st.markdown("**Discount Band Margin Impact**")
        st.dataframe(calculate_profitability_by_discount_band(lines_df), width="stretch", hide_index=True)


render()
