"""Page 3: Product Analytics — Top/bottom SKUs, category/sub-category margins, Pareto 80/20, and declining SKUs."""

from __future__ import annotations

import streamlit as st

from analytics.product_analysis import (
    analyze_product_performance,
    analyze_subcategory_profitability,
    compute_pareto_80_20,
    detect_declining_products,
    get_top_and_bottom_products,
)
from analytics.sales_analysis import analyze_sales_by_category
from utils.charts import (
    build_category_performance_plotly,
    build_pareto_plotly,
    build_top_products_plotly,
)
from utils.filters import get_active_filter
from utils.helpers import (
    cached_raw_table,
    format_currency,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Product Analytics dashboard page."""
    render_page_header(
        "Product Analytics",
        "SKU-level revenue, unit velocity, profit margins, Pareto 80/20 drivers, and declining product detection.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, _ = loaded

    if lines_df.empty:
        st.info("No product sales match the selected filters.")
        return

    products_catalog = cached_raw_table("products")
    if filters.categories:
        products_catalog = products_catalog[products_catalog["category"].isin(filters.categories)]

    prod_df = analyze_product_performance(lines_df, products_catalog)
    top_bottom = get_top_and_bottom_products(prod_df, n=10)
    subcat_df = analyze_subcategory_profitability(lines_df)
    pareto_df = compute_pareto_80_20(prod_df)
    declining_df = detect_declining_products(lines_df, top_n=15)

    active_skus = int((prod_df["units_sold"] > 0).sum())
    total_units = int(prod_df["units_sold"].sum())
    total_profit = float(prod_df["realized_profit"].sum())
    avg_margin = float(prod_df[prod_df["units_sold"] > 0]["profit_margin_pct"].mean()) if active_skus > 0 else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Catalog Products", f"{len(prod_df):,}", f"Active SKUs sold: {active_skus:,}")
    with c2:
        render_kpi_card("Total Units Sold", f"{total_units:,}", "Completed orders only")
    with c3:
        render_kpi_card("Product Profit", format_currency(total_profit), f"Avg SKU Margin: {avg_margin:.2f}%", "positive")
    with c4:
        core_cnt = int((pareto_df["pareto_tier"] == "Core 80% Driver").sum()) if not pareto_df.empty else 0
        render_kpi_card("Pareto 80% SKUs", f"{core_cnt:,}", f"Out of {len(prod_df):,} catalog SKUs")

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(build_top_products_plotly(top_bottom["top_revenue"], "Top 10 Highest Revenue Products"), width="stretch")
    with col2:
        st.plotly_chart(build_top_products_plotly(top_bottom["bottom_revenue"], "Bottom 10 Lowest Revenue Products"), width="stretch")

    col3, col4 = st.columns(2)
    with col3:
        st.plotly_chart(build_category_performance_plotly(analyze_sales_by_category(lines_df)), width="stretch")
    with col4:
        if not pareto_df.empty:
            st.plotly_chart(build_pareto_plotly(pareto_df), width="stretch")

    tab_catalog, tab_subcat, tab_decline, tab_leaders = st.tabs(
        ["Searchable Product Catalog", "Sub-Category Margin Matrix", "Declining Products", "Top & Margin Leaders"]
    )
    with tab_catalog:
        search_txt = st.text_input("Search Product Name or Sub-Category", value="", key="prod_search").strip().lower()
        view_df = prod_df.copy()
        if search_txt:
            view_df = view_df[
                view_df["product_name"].str.lower().str.contains(search_txt, na=False)
                | view_df["sub_category"].str.lower().str.contains(search_txt, na=False)
            ]
        st.dataframe(view_df, width="stretch", hide_index=True)

    with tab_subcat:
        st.dataframe(subcat_df, width="stretch", hide_index=True)

    with tab_decline:
        if declining_df.empty:
            st.info("Need at least two distinct years in the filtered range to evaluate multi-period SKU decline.")
        else:
            st.dataframe(declining_df, width="stretch", hide_index=True)

    with tab_leaders:
        l1, l2 = st.columns(2)
        with l1:
            st.markdown("**Top 10 by Units Sold**")
            st.dataframe(top_bottom["top_units"][["product_name", "category", "units_sold", "realized_revenue"]], width="stretch", hide_index=True)
        with l2:
            st.markdown("**Top 10 by Profit Margin %**")
            st.dataframe(top_bottom["top_margin"][["product_name", "category", "profit_margin_pct", "realized_profit"]], width="stretch", hide_index=True)


render()
