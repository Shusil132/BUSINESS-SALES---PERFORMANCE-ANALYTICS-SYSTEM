"""Customer behavior, retention cohorts, purchase cadence, and RFM segmentation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _assign_ntile_5(df: pd.DataFrame, sort_cols: list[str], ascending: list[bool]) -> pd.Series:
    """Deterministic PostgreSQL-equivalent NTILE(5) bucket assignment (1..5)."""
    n = len(df)
    if n == 0:
        return pd.Series(dtype=int)

    ordered = df.sort_values(sort_cols, ascending=ascending, kind="mergesort")
    base_size, remainder = divmod(n, 5)
    bucket_labels = np.empty(n, dtype=int)
    pos = 0
    for bucket in range(1, 6):
        size = base_size + (1 if bucket <= remainder else 0)
        bucket_labels[pos : pos + size] = bucket
        pos += size

    return pd.Series(bucket_labels, index=ordered.index).reindex(df.index)


def analyze_customer_lifetime(
    lines_df: pd.DataFrame,
    customers_catalog_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Compute customer lifetime revenue, profit, completed orders, AOV, and recency."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=[
                "customer_id",
                "customer_name",
                "region",
                "city",
                "completed_orders",
                "total_units",
                "lifetime_revenue",
                "lifetime_profit",
                "avg_order_value",
                "first_order_date",
                "last_order_date",
                "recency_days",
                "is_repeat_customer",
            ]
        )

    anchor_date = completed["order_date"].max()
    cust = (
        completed.groupby(["customer_id", "customer_name", "customer_region", "customer_city"], as_index=False)
        .agg(
            completed_orders=("order_id", "nunique"),
            total_units=("quantity", "sum"),
            lifetime_revenue=("line_net_revenue", "sum"),
            lifetime_profit=("line_profit", "sum"),
            first_order_date=("order_date", "min"),
            last_order_date=("order_date", "max"),
        )
        .rename(columns={"customer_region": "region", "customer_city": "city"})
    )

    if customers_catalog_df is not None and not customers_catalog_df.empty:
        cat = customers_catalog_df[["customer_id", "customer_name", "region", "city", "email", "gender", "registration_date"]]
        cust = cat.merge(
            cust.drop(columns=["customer_name", "region", "city"], errors="ignore"),
            on="customer_id",
            how="left",
        )
        cust["completed_orders"] = cust["completed_orders"].fillna(0).astype(int)
        cust["total_units"] = cust["total_units"].fillna(0).astype(int)
        cust["lifetime_revenue"] = cust["lifetime_revenue"].fillna(0.0)
        cust["lifetime_profit"] = cust["lifetime_profit"].fillna(0.0)

    cust["avg_order_value"] = (
        cust["lifetime_revenue"] / cust["completed_orders"].replace(0, pd.NA)
    ).fillna(0.0).round(2)
    cust["recency_days"] = (anchor_date - cust["last_order_date"]).dt.days
    cust["is_repeat_customer"] = cust["completed_orders"] >= 2
    cust["lifetime_revenue"] = cust["lifetime_revenue"].round(2)
    cust["lifetime_profit"] = cust["lifetime_profit"].round(2)
    return cust.sort_values(["lifetime_revenue", "customer_id"], ascending=[False, True]).reset_index(drop=True)


def compute_rfm_segmentation(lines_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute customer-level RFM scores and 5-tier segment summary matching SQL Q36.

    Segmentation logic (scored 1..5 via deterministic NTILE(5)):
    - Champions:           R >= 4, F >= 4, M >= 4
    - Loyal Customers:     R >= 3, F >= 3, M >= 3 (excluding Champions)
    - New Customers:       R >= 4, F <= 2
    - At Risk:             R <= 2, (F >= 3 or M >= 3)
    - Potential Loyalists: All remaining active buyers
    """
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(), pd.DataFrame()

    anchor_date = completed["order_date"].max()
    rfm = (
        completed.groupby(["customer_id", "customer_name", "customer_region"], as_index=False)
        .agg(
            last_order_date=("order_date", "max"),
            frequency=("order_id", "nunique"),
            monetary=("line_net_revenue", "sum"),
        )
        .rename(columns={"customer_region": "region"})
    )
    rfm["recency_days"] = (anchor_date - rfm["last_order_date"]).dt.days.astype(int)

    # Exact parity with SQL Q36 NTILE(5) ordering + customer_id tie-breaker
    rfm["r_score"] = _assign_ntile_5(rfm, ["recency_days", "customer_id"], [False, True])
    rfm["f_score"] = _assign_ntile_5(rfm, ["frequency", "customer_id"], [True, True])
    rfm["m_score"] = _assign_ntile_5(rfm, ["monetary", "customer_id"], [True, True])
    rfm["rfm_score_total"] = rfm["r_score"] + rfm["f_score"] + rfm["m_score"]

    def _classify(row: pd.Series) -> str:
        r, f, m = int(row["r_score"]), int(row["f_score"]), int(row["m_score"])
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if f >= 3 and m >= 3 and r >= 3:
            return "Loyal Customers"
        if r >= 4 and f <= 2:
            return "New Customers"
        if r <= 2 and (f >= 3 or m >= 3):
            return "At Risk"
        return "Potential Loyalists"

    rfm["rfm_segment"] = rfm.apply(_classify, axis=1)

    summary = (
        rfm.groupby("rfm_segment", as_index=False)
        .agg(
            customer_count=("customer_id", "count"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary_value=("monetary", "mean"),
            total_segment_revenue=("monetary", "sum"),
        )
        .sort_values("total_segment_revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_cust = int(summary["customer_count"].sum())
    summary["customer_share_pct"] = (
        ((summary["customer_count"] / total_cust) * 100.0).round(2) if total_cust > 0 else 0.0
    )
    summary["avg_recency_days"] = summary["avg_recency_days"].round(1)
    summary["avg_frequency"] = summary["avg_frequency"].round(2)
    summary["avg_monetary_value"] = summary["avg_monetary_value"].round(2)
    summary["total_segment_revenue"] = summary["total_segment_revenue"].round(2)
    rfm["monetary"] = rfm["monetary"].round(2)
    return rfm, summary


def analyze_customer_retention_cohorts(lines_df: pd.DataFrame) -> pd.DataFrame:
    """Build annual acquisition cohort retention matrix (% returning in subsequent years)."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return pd.DataFrame(
            columns=["cohort_year", "cohort_customers", "activity_year", "year_offset", "retained_customers", "retention_rate_pct"]
        )

    orders_unique = completed[["customer_id", "year"]].drop_duplicates()
    cohorts = (
        orders_unique.groupby("customer_id", as_index=False)["year"]
        .min()
        .rename(columns={"year": "cohort_year"})
    )
    cohort_sizes = (
        cohorts.groupby("cohort_year", as_index=False)["customer_id"]
        .count()
        .rename(columns={"customer_id": "cohort_customers"})
    )

    activity = orders_unique.merge(cohorts, on="customer_id", how="inner")
    matrix = (
        activity.groupby(["cohort_year", "year"], as_index=False)["customer_id"]
        .nunique()
        .rename(columns={"year": "activity_year", "customer_id": "retained_customers"})
        .merge(cohort_sizes, on="cohort_year", how="inner")
    )
    matrix["year_offset"] = matrix["activity_year"] - matrix["cohort_year"]
    matrix["retention_rate_pct"] = (
        (matrix["retained_customers"] / matrix["cohort_customers"]) * 100.0
    ).round(2)
    return matrix.sort_values(["cohort_year", "activity_year"]).reset_index(drop=True)


def analyze_retention_and_cadence(
    lines_df: pd.DataFrame,
    total_registered_customers: int | None = None,
) -> dict[str, Any]:
    """Compute repeat purchase rate, multi-year retention rate, and inter-purchase cadence."""
    completed = lines_df[lines_df["order_status"] == "Completed"]
    if completed.empty:
        return {
            "active_buying_customers": 0,
            "repeat_customers": 0,
            "one_time_customers": 0,
            "repeat_purchase_rate_pct": 0.0,
            "multi_year_retention_rate_pct": 0.0,
            "avg_days_between_orders": None,
            "median_days_between_orders": None,
            "zero_completed_order_customers": total_registered_customers or 0,
        }

    unique_orders = (
        completed[["customer_id", "order_id", "order_date", "year"]]
        .drop_duplicates(subset=["order_id"])
        .sort_values(["customer_id", "order_date", "order_id"])
    )
    counts = unique_orders.groupby("customer_id")["order_id"].nunique()
    active = int(len(counts))
    repeat = int((counts >= 2).sum())
    one_time = active - repeat
    repeat_rate = round((repeat / active) * 100.0, 2) if active > 0 else 0.0

    # Multi-year retention among customers whose first order occurred prior to the latest year
    max_year = int(unique_orders["year"].max())
    cust_years = unique_orders.groupby("customer_id")["year"].agg(["min", "nunique"])
    eligible_prior = cust_years[cust_years["min"] < max_year]
    retained_multi_year = int((eligible_prior["nunique"] >= 2).sum())
    multi_year_rate = (
        round((retained_multi_year / len(eligible_prior)) * 100.0, 2)
        if len(eligible_prior) > 0
        else 0.0
    )

    unique_orders["prev_order_date"] = unique_orders.groupby("customer_id")["order_date"].shift(1)
    gaps = (unique_orders["order_date"] - unique_orders["prev_order_date"]).dt.days.dropna()

    return {
        "active_buying_customers": active,
        "repeat_customers": repeat,
        "one_time_customers": one_time,
        "repeat_purchase_rate_pct": repeat_rate,
        "multi_year_retention_rate_pct": multi_year_rate,
        "avg_days_between_orders": round(float(gaps.mean()), 1) if len(gaps) > 0 else None,
        "median_days_between_orders": round(float(gaps.median()), 1) if len(gaps) > 0 else None,
        "zero_completed_order_customers": (
            max(0, total_registered_customers - active)
            if total_registered_customers is not None
            else None
        ),
    }
