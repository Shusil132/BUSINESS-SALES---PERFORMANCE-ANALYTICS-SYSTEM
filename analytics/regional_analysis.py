"""Regional and city-level sales, profit, and customer distribution analytics."""

from __future__ import annotations

import pandas as pd


def analyze_regional_performance(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Compute regional realized revenue, profit, orders, customers, AOV, and revenue share."""
    if lines_df.empty:
        return pd.DataFrame(
            columns=[
                "region",
                "total_orders",
                "completed_orders",
                "cancelled_orders",
                "cancellation_rate_pct",
                "active_customers",
                "units_sold",
                "realized_revenue",
                "realized_profit",
                "profit_margin_pct",
                "average_order_value",
                "revenue_share_pct",
            ]
        )

    all_orders = (
        lines_df[["order_id", "shipping_region", "order_status"]]
        .drop_duplicates(subset=["order_id"])
        .groupby("shipping_region", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            completed_orders=("order_status", lambda s: int((s == "Completed").sum())),
            cancelled_orders=("order_status", lambda s: int((s == "Cancelled").sum())),
        )
    )
    completed = lines_df[lines_df["order_status"] == "Completed"]
    rev_agg = completed.groupby("shipping_region", as_index=False).agg(
        active_customers=("customer_id", "nunique"),
        units_sold=("quantity", "sum"),
        realized_revenue=("line_net_revenue", "sum"),
        realized_profit=("line_profit", "sum"),
    )

    merged = all_orders.merge(rev_agg, on="shipping_region", how="left").fillna(0)
    merged = merged.rename(columns={"shipping_region": "region"})
    total_rev = float(merged["realized_revenue"].sum())

    merged["cancellation_rate_pct"] = (
        (merged["cancelled_orders"] / merged["total_orders"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    merged["profit_margin_pct"] = (
        (merged["realized_profit"] / merged["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    merged["average_order_value"] = (
        merged["realized_revenue"] / merged["completed_orders"].replace(0, pd.NA)
    ).fillna(0.0).round(2)
    merged["revenue_share_pct"] = (
        ((merged["realized_revenue"] / total_rev) * 100.0).round(2) if total_rev > 0 else 0.0
    )
    merged["realized_revenue"] = merged["realized_revenue"].round(2)
    merged["realized_profit"] = merged["realized_profit"].round(2)
    merged["active_customers"] = merged["active_customers"].astype(int)
    merged["units_sold"] = merged["units_sold"].astype(int)
    return merged.sort_values("realized_revenue", ascending=False).reset_index(drop=True)


def analyze_top_cities(lines_df: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    """Rank top cities by realized revenue, completed orders, customers, and profit."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=["city", "region", "completed_orders", "active_customers", "units_sold", "realized_revenue", "realized_profit", "average_order_value"]
        )

    cities = (
        completed.groupby(["shipping_city", "shipping_region"], as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            active_customers=("customer_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .rename(columns={"shipping_city": "city", "shipping_region": "region"})
        .sort_values("realized_revenue", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    cities["average_order_value"] = (
        cities["realized_revenue"] / cities["completed_orders"].replace(0, pd.NA)
    ).round(2)
    cities["realized_revenue"] = cities["realized_revenue"].round(2)
    cities["realized_profit"] = cities["realized_profit"].round(2)
    return cities
