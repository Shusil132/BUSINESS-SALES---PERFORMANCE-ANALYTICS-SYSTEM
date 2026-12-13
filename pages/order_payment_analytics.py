"""Page 6: Order & Payment Analytics — Order statuses, cancellations, payment methods, and revenue audit."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from analytics.kpi_calculations import calculate_executive_kpis
from analytics.order_payment_analysis import (
    analyze_order_statuses,
    analyze_payment_methods,
    analyze_payment_status_distribution,
    audit_revenue_vs_payments,
)
from analytics.visualizations import PALETTE, apply_plotly_theme
from utils.charts import build_order_status_plotly, build_payment_method_plotly
from utils.filters import get_active_filter
from utils.helpers import (
    cached_payment_audit,
    cached_raw_table,
    format_currency,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Order & Payment Analytics dashboard page."""
    render_page_header(
        "Order & Payment Analytics",
        "Order fulfillment lifecycle, cancellation rates, payment method reliability, and revenue reconciliation.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, orders_df = loaded

    if lines_df.empty or orders_df.empty:
        st.info("No order or payment records match the selected filters.")
        return

    payments_df = cached_raw_table("payments")
    audit_df = cached_payment_audit(filters)

    kpis = calculate_executive_kpis(lines_df, filters=filters)
    status_df = analyze_order_statuses(orders_df)
    valid_oids = set(orders_df["order_id"].tolist())
    pay_method_df = analyze_payment_methods(payments_df, valid_order_ids=valid_oids)
    pay_status_df = analyze_payment_status_distribution(payments_df, valid_order_ids=valid_oids)
    audit_metrics = audit_revenue_vs_payments(audit_df)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Orders", f"{kpis.total_orders:,}", f"Completed: {kpis.completed_orders:,}", "positive")
    with c2:
        render_kpi_card("Completion Rate", f"{kpis.completion_rate_pct:.2f}%", f"Open Pipeline (Pending/Proc): {kpis.pending_orders + kpis.processing_orders:,}")
    with c3:
        render_kpi_card("Cancelled Orders", f"{kpis.cancelled_orders:,}", f"Cancellation Rate: {kpis.cancellation_rate_pct:.2f}%", "negative")
    with c4:
        render_kpi_card(
            "Multi-Payment Orders",
            f"{audit_metrics['orders_with_multiple_payments']:,}",
            "Retry or refund payment chains",
        )

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(build_order_status_plotly(status_df), width="stretch")
    with col2:
        st.plotly_chart(build_payment_method_plotly(pay_method_df), width="stretch")

    col3, col4 = st.columns(2)
    with col3:
        fig_ps = px.bar(
            pay_status_df,
            x="payment_status",
            y="payment_count",
            color="payment_status",
            text="share_pct",
            color_discrete_map={
                "Completed": PALETTE.positive,
                "Pending": PALETTE.warning,
                "Failed": PALETTE.negative,
                "Refunded": PALETTE.secondary,
            },
            labels={"payment_status": "Payment Status", "payment_count": "Transaction Count"},
        )
        fig_ps.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        st.plotly_chart(apply_plotly_theme(fig_ps, "Payment Status Distribution"), width="stretch")
    with col4:
        fig_sr = px.bar(
            pay_method_df.sort_values("success_rate_pct", ascending=True),
            x="success_rate_pct",
            y="payment_method",
            orientation="h",
            color_discrete_sequence=[PALETTE.primary],
            labels={"success_rate_pct": "Success Rate (%)", "payment_method": "Payment Method"},
        )
        fig_sr.update_xaxes(ticksuffix="%", range=[0, 100])
        st.plotly_chart(apply_plotly_theme(fig_sr, "Payment Success Rate by Method (%)"), width="stretch")

    st.subheader("Anti-Double-Counting Revenue & Payment Reconciliation")
    r1, r2, r3 = st.columns(3)
    with r1:
        render_kpi_card(
            "Canonical Realized Revenue",
            format_currency(audit_metrics["canonical_realized_revenue"]),
            "Completed order lines only (authoritative)",
            "positive",
        )
    with r2:
        render_kpi_card(
            "Naive All-Payments Sum",
            format_currency(audit_metrics["naive_all_payments_sum"]),
            f"Overstates by +{format_currency(audit_metrics['overstatement_all_payments'])}",
            "negative",
        )
    with r3:
        render_kpi_card(
            "Naive Completed-Payments Sum",
            format_currency(audit_metrics["naive_completed_payments_sum"]),
            f"Refunded cancellations overstate by +{format_currency(audit_metrics['overstatement_completed_payments'])}",
            "warning",
        )

    tab_methods, tab_orders, tab_multi = st.tabs(
        ["Payment Method Metrics", "Order Status Summary", "Multi-Attempt Payment Audit"]
    )
    with tab_methods:
        st.dataframe(pay_method_df, width="stretch", hide_index=True)
    with tab_orders:
        st.dataframe(status_df, width="stretch", hide_index=True)
    with tab_multi:
        multi_df = audit_df[audit_df["payment_attempts"] > 1].sort_values("order_date", ascending=False)
        st.dataframe(multi_df.head(100), width="stretch", hide_index=True)


render()
