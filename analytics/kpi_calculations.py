"""Single-source-of-truth KPI, revenue, and profitability calculations.

All calculations follow the project's canonical financial rules:
- Realized Revenue = SUM(quantity * unit_price * (1 - discount)) for Completed orders only.
- Realized Profit  = Realized Revenue - SUM(quantity * cost_price) for Completed orders only.
- Average Order Value (AOV) = Realized Revenue / Completed Orders.
- Never sums `payments.amount` to compute revenue.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import Any

import pandas as pd

from analytics.data_extraction import (
    AnalyticsFilter,
    fetch_order_lines,
    fetch_orders_summary,
    fetch_raw_table,
)
from database.connection import run_query


@dataclass(frozen=True)
class ExecutiveKPIs:
    """Core business scorecard metrics matching SQL Q41."""

    total_revenue: float
    total_profit: float
    total_cost: float
    gross_sales: float
    discount_given: float
    profit_margin_pct: float
    total_orders: int
    completed_orders: int
    pending_orders: int
    processing_orders: int
    cancelled_orders: int
    completion_rate_pct: float
    cancellation_rate_pct: float
    average_order_value: float
    units_sold: int
    total_customers: int
    active_buying_customers: int
    repeat_customers: int
    repeat_purchase_rate_pct: float
    total_products: int
    revenue_growth_pct: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return KPIs as a dictionary."""
        return asdict(self)


def calculate_executive_kpis(
    lines_df: pd.DataFrame | None = None,
    filters: AnalyticsFilter | None = None,
    total_customers_override: int | None = None,
    total_products_override: int | None = None,
) -> ExecutiveKPIs:
    """Compute executive KPIs from enriched order lines (consistent with SQL Q41).

    When `filters` is provided and `categories` is empty, order status counts
    reflect all orders matching the date/region filter (including any order without
    category exclusions). When `categories` is active, counts reflect matching lines.
    """
    if lines_df is None:
        lines_df = fetch_order_lines(filters)

    if total_customers_override is None:
        total_customers = int(
            run_query("SELECT COUNT(*) AS cnt FROM customers;", readonly=True).iloc[0]["cnt"]
        )
    else:
        total_customers = int(total_customers_override)

    if total_products_override is None:
        total_products = int(
            run_query("SELECT COUNT(*) AS cnt FROM products;", readonly=True).iloc[0]["cnt"]
        )
    else:
        total_products = int(total_products_override)

    if lines_df.empty:
        return ExecutiveKPIs(
            total_revenue=0.0,
            total_profit=0.0,
            total_cost=0.0,
            gross_sales=0.0,
            discount_given=0.0,
            profit_margin_pct=0.0,
            total_orders=0,
            completed_orders=0,
            pending_orders=0,
            processing_orders=0,
            cancelled_orders=0,
            completion_rate_pct=0.0,
            cancellation_rate_pct=0.0,
            average_order_value=0.0,
            units_sold=0,
            total_customers=total_customers,
            active_buying_customers=0,
            repeat_customers=0,
            repeat_purchase_rate_pct=0.0,
            total_products=total_products,
            revenue_growth_pct=None,
        )

    order_status_df = lines_df[["order_id", "order_status"]].drop_duplicates(subset=["order_id"])
    total_orders = int(len(order_status_df))
    completed_orders = int((order_status_df["order_status"] == "Completed").sum())
    pending_orders = int((order_status_df["order_status"] == "Pending").sum())
    processing_orders = int((order_status_df["order_status"] == "Processing").sum())
    cancelled_orders = int((order_status_df["order_status"] == "Cancelled").sum())

    completed_lines = lines_df[lines_df["order_status"] == "Completed"]
    total_revenue = round(float(completed_lines["line_net_revenue"].sum()), 2)
    total_cost = round(float(completed_lines["line_cost"].sum()), 2)
    total_profit = round(float(completed_lines["line_profit"].sum()), 2)
    gross_sales = round(float(completed_lines["line_gross_amount"].sum()), 2)
    discount_given = round(float(completed_lines["line_discount_amount"].sum()), 2)
    units_sold = int(completed_lines["quantity"].sum())

    aov = round(total_revenue / completed_orders, 2) if completed_orders > 0 else 0.0
    margin_pct = round((total_profit / total_revenue) * 100.0, 2) if total_revenue > 0 else 0.0
    completion_rate = round((completed_orders / total_orders) * 100.0, 2) if total_orders > 0 else 0.0
    cancel_rate = round((cancelled_orders / total_orders) * 100.0, 2) if total_orders > 0 else 0.0

    cust_orders = completed_lines.groupby("customer_id")["order_id"].nunique()
    active_buying = int(len(cust_orders))
    repeat_customers = int((cust_orders >= 2).sum())
    repeat_rate = round((repeat_customers / active_buying) * 100.0, 2) if active_buying > 0 else 0.0

    # Period-over-period / latest-month revenue growth indicator
    rev_growth = _compute_latest_period_growth(completed_lines, filters)

    return ExecutiveKPIs(
        total_revenue=total_revenue,
        total_profit=total_profit,
        total_cost=total_cost,
        gross_sales=gross_sales,
        discount_given=discount_given,
        profit_margin_pct=margin_pct,
        total_orders=total_orders,
        completed_orders=completed_orders,
        pending_orders=pending_orders,
        processing_orders=processing_orders,
        cancelled_orders=cancelled_orders,
        completion_rate_pct=completion_rate,
        cancellation_rate_pct=cancel_rate,
        average_order_value=aov,
        units_sold=units_sold,
        total_customers=total_customers,
        active_buying_customers=active_buying,
        repeat_customers=repeat_customers,
        repeat_purchase_rate_pct=repeat_rate,
        total_products=total_products,
        revenue_growth_pct=rev_growth,
    )


def _compute_latest_period_growth(
    completed_lines: pd.DataFrame,
    filters: AnalyticsFilter | None,
) -> float | None:
    """Compute previous-period growth when a date range is set, else latest MoM growth."""
    if completed_lines.empty:
        return None

    if filters and filters.start_date and filters.end_date:
        span_days = (filters.end_date - filters.start_date).days + 1
        prev_end = filters.start_date - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span_days - 1)
        prev_filter = AnalyticsFilter(
            start_date=prev_start,
            end_date=prev_end,
            regions=filters.regions,
            categories=filters.categories,
            order_statuses=("Completed",),
        )
        prev_lines = fetch_order_lines(prev_filter)
        prev_rev = float(prev_lines["realized_revenue"].sum()) if not prev_lines.empty else 0.0
        curr_rev = float(completed_lines["realized_revenue"].sum())
        if prev_rev > 0:
            return round(((curr_rev - prev_rev) / prev_rev) * 100.0, 2)
        return None

    monthly = (
        completed_lines.groupby("year_month", as_index=False)["realized_revenue"]
        .sum()
        .sort_values("year_month")
    )
    if len(monthly) < 2:
        return None
    prev_m = float(monthly.iloc[-2]["realized_revenue"])
    curr_m = float(monthly.iloc[-1]["realized_revenue"])
    if prev_m <= 0:
        return None
    return round(((curr_m - prev_m) / prev_m) * 100.0, 2)


def calculate_period_comparison(filters: AnalyticsFilter) -> dict[str, Any]:
    """Compare current filtered period revenue/profit/orders against the immediately preceding window."""
    curr_lines = fetch_order_lines(filters)
    curr_kpis = calculate_executive_kpis(curr_lines, filters=filters)

    if not filters.start_date or not filters.end_date:
        return {
            "current": curr_kpis.to_dict(),
            "previous": None,
            "revenue_delta": None,
            "revenue_growth_pct": curr_kpis.revenue_growth_pct,
            "orders_delta": None,
            "profit_delta": None,
        }

    span_days = (filters.end_date - filters.start_date).days + 1
    prev_end = filters.start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    prev_filter = AnalyticsFilter(
        start_date=prev_start,
        end_date=prev_end,
        regions=filters.regions,
        categories=filters.categories,
        order_statuses=filters.order_statuses,
    )
    prev_lines = fetch_order_lines(prev_filter)
    prev_kpis = calculate_executive_kpis(
        prev_lines,
        filters=prev_filter,
        total_customers_override=curr_kpis.total_customers,
        total_products_override=curr_kpis.total_products,
    )

    rev_delta = round(curr_kpis.total_revenue - prev_kpis.total_revenue, 2)
    rev_pct = (
        round((rev_delta / prev_kpis.total_revenue) * 100.0, 2)
        if prev_kpis.total_revenue > 0
        else None
    )
    return {
        "current": curr_kpis.to_dict(),
        "previous": prev_kpis.to_dict(),
        "previous_start": prev_start.isoformat(),
        "previous_end": prev_end.isoformat(),
        "revenue_delta": rev_delta,
        "revenue_growth_pct": rev_pct,
        "orders_delta": curr_kpis.completed_orders - prev_kpis.completed_orders,
        "profit_delta": round(curr_kpis.total_profit - prev_kpis.total_profit, 2),
    }


def calculate_profitability_by_discount_band(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Analyze how discount bands affect realized revenue and profit margin."""
    completed = lines_df[lines_df["order_status"] == "Completed"].copy()
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "discount_band",
                "line_items",
                "units_sold",
                "gross_sales",
                "discount_given",
                "realized_revenue",
                "realized_profit",
                "profit_margin_pct",
            ]
        )

    def _band(d: float) -> str:
        if d == 0:
            return "0% (Full Price)"
        if d <= 0.10:
            return "1% - 10% Discount"
        if d <= 0.20:
            return "11% - 20% Discount"
        return "21%+ Discount"

    completed["discount_band"] = completed["discount"].apply(_band)
    grouped = completed.groupby("discount_band", as_index=False).agg(
        line_items=("order_detail_id", "count"),
        units_sold=("quantity", "sum"),
        gross_sales=("line_gross_amount", "sum"),
        discount_given=("line_discount_amount", "sum"),
        realized_revenue=("line_net_revenue", "sum"),
        realized_profit=("line_profit", "sum"),
    )
    grouped["profit_margin_pct"] = (
        (grouped["realized_profit"] / grouped["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    for col in ("gross_sales", "discount_given", "realized_revenue", "realized_profit"):
        grouped[col] = grouped[col].round(2)
    return grouped.sort_values("profit_margin_pct", ascending=False).reset_index(drop=True)
