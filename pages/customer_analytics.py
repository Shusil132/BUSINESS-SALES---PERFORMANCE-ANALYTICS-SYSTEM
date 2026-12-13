"""Page 4: Customer Analytics — CLV, repeat rate, cohort retention, and 5-tier RFM segmentation."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from analytics.customer_analysis import (
    analyze_customer_lifetime,
    analyze_customer_retention_cohorts,
    analyze_retention_and_cadence,
    compute_rfm_segmentation,
)
from analytics.visualizations import PALETTE, apply_plotly_theme
from utils.charts import build_cohort_retention_plotly, build_rfm_segmentation_plotly
from utils.filters import get_active_filter
from utils.helpers import (
    cached_raw_table,
    format_currency,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Customer Analytics dashboard page."""
    render_page_header(
        "Customer Analytics",
        "Customer lifetime value, repeat purchase rate, cohort retention, and 5-tier RFM segmentation.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, _ = loaded

    if lines_df.empty:
        st.info("No customer activity matches the active filters.")
        return

    customers_catalog = cached_raw_table("customers")
    if filters.regions:
        customers_catalog = customers_catalog[customers_catalog["region"].isin(filters.regions)]

    clv_df = analyze_customer_lifetime(lines_df, customers_catalog)
    retention = analyze_retention_and_cadence(lines_df, total_registered_customers=len(customers_catalog))
    rfm_customers, rfm_summary = compute_rfm_segmentation(lines_df)
    cohort_df = analyze_customer_retention_cohorts(lines_df)

    active_buyers = retention["active_buying_customers"]
    new_buyers_one_time = retention["one_time_customers"]
    avg_clv = float(clv_df[clv_df["completed_orders"] > 0]["lifetime_revenue"].mean()) if active_buyers > 0 else 0.0
    avg_freq = float(clv_df[clv_df["completed_orders"] > 0]["completed_orders"].mean()) if active_buyers > 0 else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Registered Customers", f"{len(customers_catalog):,}", f"Active buyers: {active_buyers:,}")
    with c2:
        render_kpi_card(
            "Repeat Customers",
            f"{retention['repeat_customers']:,}",
            f"Repeat Rate: {retention['repeat_purchase_rate_pct']:.2f}% (One-time: {new_buyers_one_time:,})",
            "positive",
        )
    with c3:
        render_kpi_card("Avg Customer LTV", format_currency(avg_clv), f"Avg Purchase Freq: {avg_freq:.2f} orders")
    with c4:
        cadence = retention["median_days_between_orders"]
        render_kpi_card(
            "Multi-Year Retention",
            f"{retention['multi_year_retention_rate_pct']:.2f}%",
            f"Median Cadence: {cadence} days" if cadence is not None else "Single-order window",
        )

    col1, col2 = st.columns(2)
    with col1:
        if not rfm_summary.empty:
            st.plotly_chart(build_rfm_segmentation_plotly(rfm_summary), width="stretch")
    with col2:
        reg_rev = (
            clv_df[clv_df["completed_orders"] > 0]
            .groupby("region", as_index=False)["lifetime_revenue"]
            .sum()
            .sort_values("lifetime_revenue", ascending=False)
        )
        fig_reg = px.bar(
            reg_rev,
            x="region",
            y="lifetime_revenue",
            color_discrete_sequence=[PALETTE.secondary],
            labels={"region": "Customer Home Region", "lifetime_revenue": "Lifetime Revenue ($)"},
        )
        fig_reg.update_yaxes(tickprefix="$", separatethousands=True)
        st.plotly_chart(apply_plotly_theme(fig_reg, "Lifetime Revenue by Customer Region"), width="stretch")

    with st.expander("RFM Segmentation Methodology & Scoring Logic"):
        st.markdown(
            """
            Each active buyer (`Completed` orders) is scored **1 to 5** using `NTILE(5)` quantiles across three behavioral axes:
            - **Recency (R)**: Days since last completed purchase (`5` = most recent buyer).
            - **Frequency (F)**: Count of distinct completed orders (`5` = most frequent buyer).
            - **Monetary (M)**: Total lifetime realized revenue (`5` = highest spender).

            **5-Tier Segment Rules:**
            1. **Champions**: `R >= 4`, `F >= 4`, `M >= 4`
            2. **Loyal Customers**: `R >= 3`, `F >= 3`, `M >= 3` (excluding Champions)
            3. **New Customers**: `R >= 4`, `F <= 2`
            4. **At Risk**: `R <= 2` and (`F >= 3` or `M >= 3`)
            5. **Potential Loyalists**: Remaining active buyers
            """
        )

    col_c1, col_c2 = st.columns(2)
    with col_c1:
        if not cohort_df.empty:
            st.plotly_chart(build_cohort_retention_plotly(cohort_df), width="stretch")
    with col_c2:
        st.markdown("**RFM Segment Summary**")
        st.dataframe(rfm_summary, width="stretch", hide_index=True)

    tab_top, tab_rfm, tab_atrisk = st.tabs(
        ["Top 10 Customers & Search", "RFM Customer Directory", "At-Risk Win-Back Watchlist"]
    )
    with tab_top:
        st.markdown("**Top 10 Customers by Lifetime Revenue**")
        st.dataframe(clv_df.head(10), width="stretch", hide_index=True)
        q = st.text_input("Search Customer by Name or City", value="", key="cust_search").strip().lower()
        if q:
            filtered = clv_df[
                clv_df["customer_name"].str.lower().str.contains(q, na=False)
                | clv_df["city"].str.lower().str.contains(q, na=False)
            ]
            st.dataframe(filtered, width="stretch", hide_index=True)

    with tab_rfm:
        seg_filter = st.multiselect(
            "Filter by RFM Segment",
            options=rfm_summary["rfm_segment"].tolist() if not rfm_summary.empty else [],
            default=[],
            key="rfm_seg_filter",
        )
        rfm_view = rfm_customers[rfm_customers["rfm_segment"].isin(seg_filter)] if seg_filter else rfm_customers
        st.dataframe(rfm_view.sort_values("monetary", ascending=False), width="stretch", hide_index=True)

    with tab_atrisk:
        if not rfm_customers.empty:
            at_risk_df = rfm_customers[
                (rfm_customers["rfm_segment"] == "At Risk") & (rfm_customers["recency_days"] > 180)
            ].sort_values("monetary", ascending=False)
            st.markdown(f"Identified **{len(at_risk_df):,}** At-Risk buyers inactive for > 180 days:")
            st.dataframe(at_risk_df, width="stretch", hide_index=True)


render()
