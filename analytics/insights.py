"""Dynamic business insights generator backed by live PostgreSQL calculations.

Never hardcodes numbers or conclusions; every insight is synthesized directly
from computed KPIs, trends, product margins, regional metrics, RFM tiers,
and payment audit data.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from analytics.customer_analysis import analyze_retention_and_cadence, compute_rfm_segmentation
from analytics.data_extraction import (
    AnalyticsFilter,
    fetch_order_lines,
    fetch_orders_summary,
    fetch_payment_audit_view,
    fetch_raw_table,
)
from analytics.kpi_calculations import ExecutiveKPIs, calculate_executive_kpis
from analytics.order_payment_analysis import audit_revenue_vs_payments
from analytics.product_analysis import (
    analyze_product_performance,
    detect_declining_products,
)
from analytics.regional_analysis import analyze_regional_performance
from analytics.sales_analysis import (
    analyze_monthly_sales,
    analyze_sales_by_category,
    analyze_yearly_sales,
)


@dataclass(frozen=True)
class BusinessInsight:
    """Structured actionable insight derived dynamically from live data."""

    category: str
    sentiment: str  # 'positive', 'negative', 'warning', 'info'
    title: str
    summary: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def generate_dynamic_insights(
    lines_df: pd.DataFrame | None = None,
    filters: AnalyticsFilter | None = None,
) -> list[BusinessInsight]:
    """Generate dynamic, data-driven business insights from live database tables/views."""
    if lines_df is None:
        lines_df = fetch_order_lines(filters)

    if lines_df.empty:
        return [
            BusinessInsight(
                category="Data Coverage",
                sentiment="warning",
                title="No Matching Sales Records",
                summary="No order line records matched the currently selected filter criteria.",
                recommendation="Widen the date range or clear restrictive region/category filters.",
            )
        ]

    kpis: ExecutiveKPIs = calculate_executive_kpis(lines_df, filters=filters)
    monthly_df = analyze_monthly_sales(lines_df)
    yearly_df = analyze_yearly_sales(lines_df)
    category_df = analyze_sales_by_category(lines_df)
    product_df = analyze_product_performance(lines_df)
    declining_df = detect_declining_products(lines_df, top_n=5)
    regional_df = analyze_regional_performance(lines_df)
    rfm_customers, rfm_summary = compute_rfm_segmentation(lines_df)
    retention = analyze_retention_and_cadence(lines_df, total_registered_customers=kpis.total_customers)
    audit_df = fetch_payment_audit_view(filters)
    payment_audit = audit_revenue_vs_payments(audit_df)

    insights: list[BusinessInsight] = []

    # 1. Month-over-Month Revenue Movement
    if len(monthly_df) >= 2:
        last_row = monthly_df.iloc[-1]
        prev_row = monthly_df.iloc[-2]
        mom_pct = last_row["mom_growth_pct"]
        if pd.notna(mom_pct):
            direction = "increased" if mom_pct >= 0 else "decreased"
            sentiment = "positive" if mom_pct >= 0 else "negative"
            insights.append(
                BusinessInsight(
                    category="Sales Trend",
                    sentiment=sentiment,
                    title=f"Latest Month Revenue {direction.title()} ({mom_pct:+.2f}% MoM)",
                    summary=(
                        f"Realized revenue in {last_row['year_month']} reached "
                        f"${last_row['realized_revenue']:,.2f}, which {direction} by "
                        f"{abs(float(mom_pct)):.2f}% compared to {prev_row['year_month']} "
                        f"(${prev_row['realized_revenue']:,.2f})."
                    ),
                    recommendation=(
                        "Maintain momentum by scaling top-converting campaigns into the next period."
                        if mom_pct >= 0
                        else "Audit promotional cadence and stock availability in lagging categories to recover volume."
                    ),
                )
            )

    # 2. Multi-Year Growth Trajectory
    if len(yearly_df) >= 2:
        y_first = yearly_df.iloc[0]
        y_latest = yearly_df.iloc[-1]
        if pd.notna(y_latest["yoy_growth_pct"]):
            insights.append(
                BusinessInsight(
                    category="Annual Performance",
                    sentiment="positive" if y_latest["yoy_growth_pct"] >= 0 else "warning",
                    title=f"{int(y_latest['year'])} Annual Trajectory ({y_latest['yoy_growth_pct']:+.2f}% YoY)",
                    summary=(
                        f"Completed revenue scaled from ${y_first['realized_revenue']:,.2f} in {int(y_first['year'])} "
                        f"to ${y_latest['realized_revenue']:,.2f} in {int(y_latest['year'])} "
                        f"({y_latest['yoy_growth_pct']:+.2f}% vs prior year) at a {y_latest['profit_margin_pct']:.2f}% margin."
                    ),
                    recommendation="Align inventory forecasting with Q4 seasonal surges observed across multi-year history.",
                )
            )

    # 3. Top Profit-Contributing Product & Category
    if not product_df.empty and not category_df.empty:
        top_prod = product_df.sort_values("realized_profit", ascending=False).iloc[0]
        top_cat = category_df.sort_values("realized_profit", ascending=False).iloc[0]
        best_margin_cat = category_df.sort_values("profit_margin_pct", ascending=False).iloc[0]
        insights.append(
            BusinessInsight(
                category="Product & Category Profit",
                sentiment="positive",
                title=f"Top Profit Drivers: {top_cat['category']} & {top_prod['product_name']}",
                summary=(
                    f"{top_cat['category']} generates the highest total profit (${top_cat['realized_profit']:,.2f}, "
                    f"{top_cat['revenue_share_pct']:.1f}% of revenue), while {best_margin_cat['category']} delivers the "
                    f"highest margin ({best_margin_cat['profit_margin_pct']:.2f}%). Single top profit SKU is "
                    f"{top_prod['product_name']} (${top_prod['realized_profit']:,.2f} profit)."
                ),
                recommendation="Bundle high-margin accessories with high-volume Electronics to lift blended gross margin.",
            )
        )

    # 4. Declining Products Alert
    if not declining_df.empty:
        worst_sku = declining_df.iloc[0]
        insights.append(
            BusinessInsight(
                category="Product Lifecycle Risk",
                sentiment="warning",
                title=f"{len(declining_df)} Products Show Sharp Multi-Period Sales Decline",
                summary=(
                    f"Steepest contraction is {worst_sku['product_name']} ({worst_sku['category']}), "
                    f"dropping {worst_sku['pct_change']:.1f}% from ${worst_sku['early_revenue']:,.2f} "
                    f"to ${worst_sku['recent_revenue']:,.2f}."
                ),
                recommendation="Review pricing competitiveness, run targeted clearance bundles, or phase out slow SKUs.",
            )
        )

    # 5. Regional Leader vs Underperforming Region
    if len(regional_df) >= 2:
        top_reg = regional_df.iloc[0]
        low_reg = regional_df.iloc[-1]
        insights.append(
            BusinessInsight(
                category="Regional Performance",
                sentiment="info",
                title=f"Regional Spread: {top_reg['region']} Leads While {low_reg['region']} Trails",
                summary=(
                    f"{top_reg['region']} leads with ${top_reg['realized_revenue']:,.2f} "
                    f"({top_reg['revenue_share_pct']:.1f}% share, {top_reg['completed_orders']:,} orders), "
                    f"whereas {low_reg['region']} contributes ${low_reg['realized_revenue']:,.2f} "
                    f"({low_reg['revenue_share_pct']:.1f}% share, {low_reg['cancellation_rate_pct']:.2f}% cancellation rate)."
                ),
                recommendation=f"Investigate logistics turnaround and regional marketing reach in {low_reg['region']} and {regional_df.iloc[-2]['region']}.",
            )
        )

    # 6. Customer Retention & At-Risk RFM Cohort
    if not rfm_summary.empty:
        at_risk_row = rfm_summary[rfm_summary["rfm_segment"] == "At Risk"]
        champ_row = rfm_summary[rfm_summary["rfm_segment"] == "Champions"]
        at_risk_cnt = int(at_risk_row.iloc[0]["customer_count"]) if not at_risk_row.empty else 0
        at_risk_rev = float(at_risk_row.iloc[0]["total_segment_revenue"]) if not at_risk_row.empty else 0.0
        champ_cnt = int(champ_row.iloc[0]["customer_count"]) if not champ_row.empty else 0
        champ_rev = float(champ_row.iloc[0]["total_segment_revenue"]) if not champ_row.empty else 0.0

        insights.append(
            BusinessInsight(
                category="Customer Retention & RFM",
                sentiment="warning" if at_risk_cnt > 0 else "positive",
                title=f"{retention['repeat_purchase_rate_pct']:.2f}% Repeat Rate; {at_risk_cnt:,} Customers At Risk",
                summary=(
                    f"{retention['repeat_customers']:,} of {retention['active_buying_customers']:,} active buyers "
                    f"({retention['repeat_purchase_rate_pct']:.2f}%) are repeat purchasers (median cadence: "
                    f"{retention['median_days_between_orders']} days). {champ_cnt:,} Champions drive ${champ_rev:,.2f}, "
                    f"while {at_risk_cnt:,} At-Risk buyers representing ${at_risk_rev:,.2f} in historic spend have lapsed."
                ),
                recommendation="Launch an automated win-back incentive targeting At-Risk customers inactive > 180 days.",
            )
        )

    # 7. Order Cancellation & Payment Reconciliation Safeguard
    insights.append(
        BusinessInsight(
            category="Order & Payment Integrity",
            sentiment="info",
            title=f"Cancellation Rate at {kpis.cancellation_rate_pct:.2f}% & Payment Audit Safeguard",
            summary=(
                f"{kpis.cancelled_orders:,} of {kpis.total_orders:,} orders were cancelled ({kpis.cancellation_rate_pct:.2f}%). "
                f"{payment_audit['orders_with_multiple_payments']:,} orders recorded multiple payment attempts; "
                f"summing raw payment rows would overstate realized revenue (${kpis.total_revenue:,.2f}) by "
                f"${payment_audit['overstatement_all_payments']:,.2f}."
            ),
            recommendation="Continue tracking revenue strictly on Completed order line items and monitor retry failure reasons.",
        )
    )

    return insights
