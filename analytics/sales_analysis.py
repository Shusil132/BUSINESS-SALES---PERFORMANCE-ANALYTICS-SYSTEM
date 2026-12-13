"""Sales & Time-Series Analytics module.

Provides daily, monthly, quarterly, and yearly revenue/profit trends,
MoM/YoY growth, 3-month rolling averages, and category breakdowns.
"""

from __future__ import annotations

import pandas as pd


def analyze_daily_sales(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily realized sales, orders, units, and profit."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=["order_date", "completed_orders", "units_sold", "realized_revenue", "realized_profit"]
        )
    daily = (
        completed.groupby("order_date", as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .sort_values("order_date")
        .reset_index(drop=True)
    )
    daily["realized_revenue"] = daily["realized_revenue"].round(2)
    daily["realized_profit"] = daily["realized_profit"].round(2)
    return daily


def analyze_monthly_sales(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly revenue, profit, AOV, MoM growth, YoY growth, and 3M rolling avg."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "year",
                "month",
                "month_name",
                "year_month",
                "completed_orders",
                "active_customers",
                "units_sold",
                "realized_revenue",
                "realized_profit",
                "average_order_value",
                "profit_margin_pct",
                "mom_growth_pct",
                "yoy_growth_pct",
                "rolling_3m_avg_revenue",
                "cumulative_revenue",
            ]
        )

    monthly = (
        completed.groupby(["year", "month", "month_name", "year_month"], as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            active_customers=("customer_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .sort_values("year_month")
        .reset_index(drop=True)
    )
    monthly["average_order_value"] = (
        monthly["realized_revenue"] / monthly["completed_orders"].replace(0, pd.NA)
    ).round(2)
    monthly["profit_margin_pct"] = (
        (monthly["realized_profit"] / monthly["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).round(2)
    monthly["prev_month_revenue"] = monthly["realized_revenue"].shift(1)
    monthly["mom_growth_pct"] = (
        ((monthly["realized_revenue"] - monthly["prev_month_revenue"]) / monthly["prev_month_revenue"])
        * 100.0
    ).round(2)

    # Same-month prior-year lookup (safe even if intermediate months are filtered out)
    rev_lookup = {
        (int(r["year"]), int(r["month"])): float(r["realized_revenue"])
        for _, r in monthly.iterrows()
    }
    prev_yr_vals = [
        rev_lookup.get((int(r["year"]) - 1, int(r["month"]))) for _, r in monthly.iterrows()
    ]
    monthly["prev_year_month_revenue"] = prev_yr_vals
    monthly["yoy_growth_pct"] = (
        (
            (monthly["realized_revenue"] - monthly["prev_year_month_revenue"])
            / monthly["prev_year_month_revenue"]
        )
        * 100.0
    ).round(2)

    monthly["rolling_3m_avg_revenue"] = (
        monthly["realized_revenue"].rolling(window=3, min_periods=1).mean().round(2)
    )
    monthly["cumulative_revenue"] = monthly["realized_revenue"].cumsum().round(2)
    monthly["realized_revenue"] = monthly["realized_revenue"].round(2)
    monthly["realized_profit"] = monthly["realized_profit"].round(2)
    return monthly


def analyze_quarterly_sales(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate quarterly sales, profit, and QoQ growth."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "year",
                "quarter",
                "quarter_label",
                "completed_orders",
                "units_sold",
                "realized_revenue",
                "realized_profit",
                "profit_margin_pct",
                "qoq_growth_pct",
            ]
        )

    quarterly = (
        completed.groupby(["year", "quarter", "quarter_label"], as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .sort_values(["year", "quarter"])
        .reset_index(drop=True)
    )
    quarterly["profit_margin_pct"] = (
        (quarterly["realized_profit"] / quarterly["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).round(2)
    prev_q = quarterly["realized_revenue"].shift(1)
    quarterly["qoq_growth_pct"] = (
        ((quarterly["realized_revenue"] - prev_q) / prev_q) * 100.0
    ).round(2)
    quarterly["realized_revenue"] = quarterly["realized_revenue"].round(2)
    quarterly["realized_profit"] = quarterly["realized_profit"].round(2)
    return quarterly


def analyze_yearly_sales(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate annual sales, orders, active customers, profit, and YoY growth."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "year",
                "completed_orders",
                "active_customers",
                "units_sold",
                "realized_revenue",
                "realized_profit",
                "profit_margin_pct",
                "yoy_growth_pct",
            ]
        )

    yearly = (
        completed.groupby("year", as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            active_customers=("customer_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .sort_values("year")
        .reset_index(drop=True)
    )
    yearly["profit_margin_pct"] = (
        (yearly["realized_profit"] / yearly["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).round(2)
    prev_y = yearly["realized_revenue"].shift(1)
    yearly["yoy_growth_pct"] = (((yearly["realized_revenue"] - prev_y) / prev_y) * 100.0).round(2)
    yearly["realized_revenue"] = yearly["realized_revenue"].round(2)
    yearly["realized_profit"] = yearly["realized_profit"].round(2)
    return yearly


def analyze_sales_by_category(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate realized revenue, profit, margin %, and share by product category."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "category",
                "completed_orders",
                "units_sold",
                "realized_revenue",
                "total_cost",
                "realized_profit",
                "profit_margin_pct",
                "revenue_share_pct",
            ]
        )

    cat = (
        completed.groupby("category", as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            total_cost=("line_cost", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .sort_values("realized_revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_rev = float(cat["realized_revenue"].sum())
    cat["profit_margin_pct"] = (
        (cat["realized_profit"] / cat["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).round(2)
    cat["revenue_share_pct"] = (
        ((cat["realized_revenue"] / total_rev) * 100.0).round(2) if total_rev > 0 else 0.0
    )
    for col in ("realized_revenue", "total_cost", "realized_profit"):
        cat[col] = cat[col].round(2)
    return cat


def analyze_weekday_vs_weekend(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Compare weekend vs weekday completed order metrics."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(columns=["day_type", "completed_orders", "realized_revenue", "average_order_value"])

    grouped = completed.groupby("is_weekend", as_index=False).agg(
        completed_orders=("order_id", "nunique"),
        units_sold=("quantity", "sum"),
        realized_revenue=("line_net_revenue", "sum"),
        realized_profit=("line_profit", "sum"),
    )
    grouped["day_type"] = grouped["is_weekend"].map({True: "Weekend", False: "Weekday"})
    grouped["average_order_value"] = (
        grouped["realized_revenue"] / grouped["completed_orders"].replace(0, pd.NA)
    ).round(2)
    grouped["realized_revenue"] = grouped["realized_revenue"].round(2)
    grouped["realized_profit"] = grouped["realized_profit"].round(2)
    return grouped[["day_type", "completed_orders", "units_sold", "realized_revenue", "realized_profit", "average_order_value"]]
