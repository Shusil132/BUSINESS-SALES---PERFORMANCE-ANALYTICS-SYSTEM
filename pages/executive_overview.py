"""Page 1: Executive Overview — Headline KPIs, core performance charts, and dynamic insights."""

from __future__ import annotations

import streamlit as st

from analytics.insights import generate_dynamic_insights
from analytics.kpi_calculations import calculate_executive_kpis, calculate_period_comparison
from analytics.order_payment_analysis import analyze_order_statuses, analyze_payment_methods
from analytics.product_analysis import analyze_product_performance, get_top_and_bottom_products
from analytics.regional_analysis import analyze_regional_performance
from analytics.sales_analysis import analyze_monthly_sales, analyze_sales_by_category
from utils.charts import (
    build_category_performance_plotly,
    build_monthly_revenue_plotly,
    build_order_status_plotly,
    build_payment_method_plotly,
    build_regional_performance_plotly,
    build_top_products_plotly,
)
from utils.filters import get_active_filter
from utils.helpers import (
    cached_raw_table,
    format_currency,
    format_pct,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Executive Overview dashboard page."""
    render_page_header(
        "Executive Overview",
        "Real-time business performance scorecard, revenue & profit trends, and automated insights.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, orders_df = loaded

    if lines_df.empty:
        st.info("No records match the selected filters. Adjust your date range, region, or category filters.")
        return

    products_df = cached_raw_table("products")
    customers_df = cached_raw_table("customers")
    payments_df = cached_raw_table("payments")

    kpis = calculate_executive_kpis(
        lines_df,
        filters=filters,
        total_customers_override=len(customers_df),
        total_products_override=len(products_df),
    )
    period_comp = calculate_period_comparison(filters)

    # Row 1: 4 Primary Financial & Volume KPIs
    c1, c2, c3, c4 = st.columns(4)
    rev_growth = period_comp.get("revenue_growth_pct")
    rev_sentiment = "positive" if (rev_growth is not None and rev_growth >= 0) else ("negative" if rev_growth is not None else "neutral")
    with c1:
        render_kpi_card(
            "Total Revenue",
            format_currency(kpis.total_revenue),
            f"vs prior period: {format_pct(rev_growth)}" if filters.start_date else f"Latest MoM: {format_pct(rev_growth)}",
            rev_sentiment,
        )
    with c2:
        render_kpi_card(
            "Total Profit",
            format_currency(kpis.total_profit),
            f"COGS: {format_currency(kpis.total_cost)}",
            "positive" if kpis.total_profit > 0 else "negative",
        )
    with c3:
        render_kpi_card(
            "Profit Margin",
            f"{kpis.profit_margin_pct:.2f}%",
            f"Discounts given: {format_currency(kpis.discount_given)}",
            "neutral",
        )
    with c4:
        render_kpi_card(
            "Average Order Value",
            format_currency(kpis.average_order_value),
            f"Units sold: {kpis.units_sold:,}",
            "neutral",
        )

    # Row 2: 4 Operational & Customer KPIs
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_kpi_card(
            "Total Orders",
            f"{kpis.total_orders:,}",
            f"Completed: {kpis.completed_orders:,} ({kpis.completion_rate_pct:.1f}%)",
            "positive",
        )
    with c6:
        render_kpi_card(
            "Total Customers",
            f"{kpis.total_customers:,}",
            f"Active buyers: {kpis.active_buying_customers:,} ({kpis.repeat_purchase_rate_pct:.1f}% repeat)",
            "neutral",
        )
    with c7:
        render_kpi_card(
            "Total Products",
            f"{kpis.total_products:,}",
            f"Active SKUs sold: {lines_df[lines_df['order_status'] == 'Completed']['product_id'].nunique():,}",
            "neutral",
        )
    with c8:
        render_kpi_card(
            "Revenue Growth",
            format_pct(rev_growth),
            f"Cancellation rate: {kpis.cancellation_rate_pct:.2f}%",
            rev_sentiment,
        )

    # Row 3: Monthly Revenue Trend & Category Performance
    monthly_df = analyze_monthly_sales(lines_df)
    cat_df = analyze_sales_by_category(lines_df)
    col_left, col_right = st.columns((1.35, 1.0))
    with col_left:
        st.plotly_chart(build_monthly_revenue_plotly(monthly_df), width="stretch")
    with col_right:
        st.plotly_chart(build_category_performance_plotly(cat_df), width="stretch")

    # Row 4: Regional Revenue & Top 10 Products
    regional_df = analyze_regional_performance(lines_df)
    prod_df = analyze_product_performance(lines_df, products_df)
    top_bottom = get_top_and_bottom_products(prod_df, n=10)

    col_r1, col_r2 = st.columns(2)
    with col_r1:
        st.plotly_chart(build_regional_performance_plotly(regional_df), width="stretch")
    with col_r2:
        st.plotly_chart(build_top_products_plotly(top_bottom["top_revenue"]), width="stretch")

    # Row 5: Order Status & Payment Method Distributions
    status_df = analyze_order_statuses(orders_df)
    pay_method_df = analyze_payment_methods(payments_df, set(orders_df["order_id"].tolist()))

    col_p1, col_p2 = st.columns(2)
    with col_p1:
        st.plotly_chart(build_order_status_plotly(status_df), width="stretch")
    with col_p2:
        st.plotly_chart(build_payment_method_plotly(pay_method_df), width="stretch")

    # Row 6: Dynamic Business Insights
    st.subheader("Automated Business Insights")
    insights = generate_dynamic_insights(lines_df, filters=filters)
    ins_cols = st.columns(2)
    for idx, item in enumerate(insights):
        with ins_cols[idx % 2]:
            st.markdown(
                f"""
                <div class="insight-card {item.sentiment}">
                    <div class="insight-title">[{item.category}] {item.title}</div>
                    <div class="insight-body">{item.summary}</div>
                    <div class="insight-rec">Recommendation: {item.recommendation}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


render()
