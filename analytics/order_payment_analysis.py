"""Order lifecycle and payment method reconciliation analytics."""

from __future__ import annotations

from typing import Any

import pandas as pd


def analyze_order_statuses(orders_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize order volume, share %, and net order value by order_status."""
    if orders_df.empty:
        return pd.DataFrame(
            columns=["order_status", "order_count", "order_share_pct", "order_net_value", "realized_revenue"]
        )

    grouped = (
        orders_df.groupby("order_status", as_index=False)
        .agg(
            order_count=("order_id", "count"),
            order_net_value=("order_net_value", "sum"),
            realized_revenue=("realized_revenue", "sum"),
        )
        .sort_values("order_count", ascending=False)
        .reset_index(drop=True)
    )
    total_orders = int(grouped["order_count"].sum())
    grouped["order_share_pct"] = (
        ((grouped["order_count"] / total_orders) * 100.0).round(2) if total_orders > 0 else 0.0
    )
    grouped["order_net_value"] = grouped["order_net_value"].round(2)
    grouped["realized_revenue"] = grouped["realized_revenue"].round(2)
    return grouped


def analyze_payment_methods(
    payments_df: pd.DataFrame,
    valid_order_ids: set[int] | None = None,
) -> pd.DataFrame:
    """Analyze payment transactions by payment_method and status success rates."""
    df = payments_df.copy()
    if valid_order_ids is not None:
        df = df[df["order_id"].isin(valid_order_ids)]

    if df.empty:
        return pd.DataFrame(
            columns=[
                "payment_method",
                "total_attempts",
                "successful_payments",
                "pending_payments",
                "failed_payments",
                "refunded_payments",
                "success_rate_pct",
                "attempt_share_pct",
                "settled_amount",
            ]
        )

    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    grouped = df.groupby("payment_method", as_index=False).agg(
        total_attempts=("payment_id", "count"),
        successful_payments=("payment_status", lambda s: int((s == "Completed").sum())),
        pending_payments=("payment_status", lambda s: int((s == "Pending").sum())),
        failed_payments=("payment_status", lambda s: int((s == "Failed").sum())),
        refunded_payments=("payment_status", lambda s: int((s == "Refunded").sum())),
        settled_amount=(
            "amount",
            lambda s: float(s[df.loc[s.index, "payment_status"] == "Completed"].sum()),
        ),
    )
    total_attempts = int(grouped["total_attempts"].sum())
    grouped["success_rate_pct"] = (
        (grouped["successful_payments"] / grouped["total_attempts"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    grouped["attempt_share_pct"] = (
        ((grouped["total_attempts"] / total_attempts) * 100.0).round(2)
        if total_attempts > 0
        else 0.0
    )
    grouped["settled_amount"] = grouped["settled_amount"].round(2)
    return grouped.sort_values("total_attempts", ascending=False).reset_index(drop=True)


def analyze_payment_status_distribution(
    payments_df: pd.DataFrame,
    valid_order_ids: set[int] | None = None,
) -> pd.DataFrame:
    """Summarize payment counts and amounts by payment_status."""
    df = payments_df.copy()
    if valid_order_ids is not None:
        df = df[df["order_id"].isin(valid_order_ids)]

    if df.empty:
        return pd.DataFrame(columns=["payment_status", "payment_count", "share_pct", "total_amount"])

    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    grouped = (
        df.groupby("payment_status", as_index=False)
        .agg(payment_count=("payment_id", "count"), total_amount=("amount", "sum"))
        .sort_values("payment_count", ascending=False)
        .reset_index(drop=True)
    )
    total_cnt = int(grouped["payment_count"].sum())
    grouped["share_pct"] = ((grouped["payment_count"] / total_cnt) * 100.0).round(2) if total_cnt > 0 else 0.0
    grouped["total_amount"] = grouped["total_amount"].round(2)
    return grouped


def audit_revenue_vs_payments(audit_df: pd.DataFrame) -> dict[str, Any]:
    """Quantify why naive payment summation overstates canonical realized revenue."""
    if audit_df.empty:
        return {
            "total_orders": 0,
            "orders_with_multiple_payments": 0,
            "canonical_realized_revenue": 0.0,
            "naive_all_payments_sum": 0.0,
            "naive_completed_payments_sum": 0.0,
            "overstatement_all_payments": 0.0,
            "overstatement_completed_payments": 0.0,
        }

    canonical_rev = round(float(audit_df["realized_revenue"].sum()), 2)
    raw_pay_sum = round(float(audit_df["raw_payment_sum"].sum()), 2)
    comp_pay_sum = round(float(audit_df["completed_payment_sum"].sum()), 2)
    return {
        "total_orders": int(len(audit_df)),
        "orders_with_multiple_payments": int((audit_df["payment_attempts"] > 1).sum()),
        "canonical_realized_revenue": canonical_rev,
        "naive_all_payments_sum": raw_pay_sum,
        "naive_completed_payments_sum": comp_pay_sum,
        "overstatement_all_payments": round(raw_pay_sum - canonical_rev, 2),
        "overstatement_completed_payments": round(comp_pay_sum - canonical_rev, 2),
    }
