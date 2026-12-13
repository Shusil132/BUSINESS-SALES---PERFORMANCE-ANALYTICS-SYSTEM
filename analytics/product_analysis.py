"""Product performance, profitability, Pareto 80/20, and lifecycle trend analytics."""

from __future__ import annotations

import pandas as pd


def analyze_product_performance(
    lines_df: pd.DataFrame,
    products_catalog_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Compute SKU-level units sold, revenue, COGS, profit, margin %, and discount %."""
    completed = lines_df[lines_df["order_status"] == "Completed"]

    if completed.empty and products_catalog_df is None:
        return pd.DataFrame(
            columns=[
                "product_id",
                "product_name",
                "category",
                "sub_category",
                "catalog_price",
                "cost_price",
                "stock_quantity",
                "completed_orders",
                "units_sold",
                "avg_discount_pct",
                "realized_revenue",
                "realized_cost",
                "realized_profit",
                "profit_margin_pct",
            ]
        )

    if not completed.empty:
        agg = completed.groupby(
            ["product_id", "product_name", "category", "sub_category"], as_index=False
        ).agg(
            completed_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            avg_discount_pct=("discount", lambda s: round(float(s.mean()) * 100.0, 2)),
            realized_revenue=("line_net_revenue", "sum"),
            realized_cost=("line_cost", "sum"),
            realized_profit=("line_profit", "sum"),
        )
    else:
        agg = pd.DataFrame(
            columns=[
                "product_id",
                "product_name",
                "category",
                "sub_category",
                "completed_orders",
                "units_sold",
                "avg_discount_pct",
                "realized_revenue",
                "realized_cost",
                "realized_profit",
            ]
        )

    if products_catalog_df is not None and not products_catalog_df.empty:
        cat_cols = products_catalog_df[
            ["product_id", "product_name", "category", "sub_category", "unit_price", "cost_price", "stock_quantity"]
        ].rename(columns={"unit_price": "catalog_price"})
        merged = cat_cols.merge(
            agg.drop(columns=["product_name", "category", "sub_category"], errors="ignore"),
            on="product_id",
            how="left",
        )
    else:
        merged = agg.copy()
        merged["catalog_price"] = pd.NA
        merged["cost_price"] = pd.NA
        merged["stock_quantity"] = pd.NA

    for col in ("completed_orders", "units_sold"):
        merged[col] = merged[col].fillna(0).astype(int)
    for col in ("avg_discount_pct", "realized_revenue", "realized_cost", "realized_profit"):
        merged[col] = merged[col].fillna(0.0)

    merged["profit_margin_pct"] = (
        (merged["realized_profit"] / merged["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)

    for col in ("realized_revenue", "realized_cost", "realized_profit"):
        merged[col] = merged[col].round(2)

    return merged.sort_values("realized_revenue", ascending=False).reset_index(drop=True)


def get_top_and_bottom_products(
    product_perf_df: pd.DataFrame,
    n: int = 10,
) -> dict[str, pd.DataFrame]:
    """Return top revenue, top units, highest margin, and lowest-performing products."""
    if product_perf_df.empty:
        empty = product_perf_df.copy()
        return {
            "top_revenue": empty,
            "top_units": empty,
            "top_margin": empty,
            "bottom_revenue": empty,
        }

    active = product_perf_df[product_perf_df["units_sold"] > 0]
    return {
        "top_revenue": product_perf_df.sort_values("realized_revenue", ascending=False).head(n).reset_index(drop=True),
        "top_units": product_perf_df.sort_values("units_sold", ascending=False).head(n).reset_index(drop=True),
        "top_margin": active.sort_values(["profit_margin_pct", "realized_profit"], ascending=[False, False]).head(n).reset_index(drop=True),
        "bottom_revenue": product_perf_df.sort_values(["realized_revenue", "units_sold"], ascending=[True, True]).head(n).reset_index(drop=True),
    }


def analyze_subcategory_profitability(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Analyze revenue, cost, profit, and margin classification by category & sub-category."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "category",
                "sub_category",
                "completed_orders",
                "units_sold",
                "realized_revenue",
                "total_cost",
                "realized_profit",
                "profit_margin_pct",
                "margin_tier",
            ]
        )

    sub = (
        completed.groupby(["category", "sub_category"], as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            realized_revenue=("line_net_revenue", "sum"),
            total_cost=("line_cost", "sum"),
            realized_profit=("line_profit", "sum"),
        )
        .sort_values("realized_profit", ascending=False)
        .reset_index(drop=True)
    )
    sub["profit_margin_pct"] = (
        (sub["realized_profit"] / sub["realized_revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    sub["margin_tier"] = sub["profit_margin_pct"].apply(
        lambda m: "High Margin (40%+)" if m >= 40 else ("Healthy Margin (25-39%)" if m >= 25 else "Thin Margin (<25%)")
    )
    for col in ("realized_revenue", "total_cost", "realized_profit"):
        sub[col] = sub[col].round(2)
    return sub


def detect_declining_products(
    lines_df: pd.DataFrame,
    top_n: int = 15,
) -> pd.DataFrame:
    """Compare early half vs recent half of active years to detect declining SKUs."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "product_id",
                "product_name",
                "category",
                "early_revenue",
                "recent_revenue",
                "revenue_change",
                "pct_change",
            ]
        )

    years = sorted(completed["year"].unique().tolist())
    if len(years) < 2:
        return pd.DataFrame(
            columns=[
                "product_id",
                "product_name",
                "category",
                "early_revenue",
                "recent_revenue",
                "revenue_change",
                "pct_change",
            ]
        )

    mid = len(years) // 2
    early_years = set(years[:mid])
    recent_years = set(years[mid:])

    early = (
        completed[completed["year"].isin(early_years)]
        .groupby(["product_id", "product_name", "category"], as_index=False)["line_net_revenue"]
        .sum()
        .rename(columns={"line_net_revenue": "early_revenue"})
    )
    recent = (
        completed[completed["year"].isin(recent_years)]
        .groupby(["product_id"], as_index=False)["line_net_revenue"]
        .sum()
        .rename(columns={"line_net_revenue": "recent_revenue"})
    )

    merged = early.merge(recent, on="product_id", how="left").fillna({"recent_revenue": 0.0})
    merged["revenue_change"] = (merged["recent_revenue"] - merged["early_revenue"]).round(2)
    merged["pct_change"] = (
        (merged["revenue_change"] / merged["early_revenue"].replace(0, pd.NA)) * 100.0
    ).round(2)
    merged["early_revenue"] = merged["early_revenue"].round(2)
    merged["recent_revenue"] = merged["recent_revenue"].round(2)

    declining = merged[merged["revenue_change"] < 0].sort_values(
        ["pct_change", "revenue_change"], ascending=[True, True]
    )
    return declining.head(top_n).reset_index(drop=True)


def compute_pareto_80_20(product_perf_df: pd.DataFrame) -> pd.DataFrame:
    """Compute cumulative revenue contribution and Pareto 80/20 classification."""
    if product_perf_df.empty:
        return pd.DataFrame()
    df = product_perf_df.sort_values(
        ["realized_revenue", "product_id"], ascending=[False, True]
    ).copy()
    total_rev = float(df["realized_revenue"].sum())
    df["cumulative_revenue"] = df["realized_revenue"].cumsum().round(2)
    df["cumulative_revenue_pct"] = (
        ((df["cumulative_revenue"] / total_rev) * 100.0).round(2) if total_rev > 0 else 0.0
    )
    df["pareto_tier"] = df["cumulative_revenue_pct"].apply(
        lambda pct: "Core 80% Driver" if pct <= 80.0 else "Long Tail (Remaining 20%)"
    )
    return df.reset_index(drop=True)
