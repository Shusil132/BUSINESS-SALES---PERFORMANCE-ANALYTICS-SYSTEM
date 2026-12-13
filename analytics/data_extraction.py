"""Parameterized PostgreSQL data extraction layer for analytics and dashboarding.

All queries run over read-only PostgreSQL connections (`readonly=True`) using
SQLAlchemy bound parameters (`text()`) and consume canonical analytical views
wherever appropriate.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from database.connection import run_query


@dataclass(frozen=True)
class AnalyticsFilter:
    """Reusable filter specification shared across Python analytics and Streamlit UI."""

    start_date: date | None = None
    end_date: date | None = None
    regions: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    order_statuses: tuple[str, ...] = ()

    def to_sql_conditions(
        self,
        date_col: str = "order_date",
        region_col: str = "shipping_region",
        category_col: str | None = "category",
        status_col: str | None = "order_status",
    ) -> tuple[str, dict[str, Any]]:
        """Build parameterized SQL WHERE clause and parameter dict."""
        clauses: list[str] = ["1=1"]
        params: dict[str, Any] = {}

        if self.start_date is not None:
            clauses.append(f"{date_col} >= :start_date")
            params["start_date"] = self.start_date
        if self.end_date is not None:
            clauses.append(f"{date_col} <= :end_date")
            params["end_date"] = self.end_date
        if self.regions:
            clauses.append(f"{region_col} = ANY(:regions)")
            params["regions"] = list(self.regions)
        if self.categories and category_col:
            clauses.append(f"{category_col} = ANY(:categories)")
            params["categories"] = list(self.categories)
        if self.order_statuses and status_col:
            clauses.append(f"{status_col} = ANY(:order_statuses)")
            params["order_statuses"] = list(self.order_statuses)

        return " AND ".join(clauses), params


def _coerce_numeric_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Convert PostgreSQL Decimal/Numeric columns cleanly to float64."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def fetch_order_lines(filters: AnalyticsFilter | None = None) -> pd.DataFrame:
    """Fetch line-level data from `vw_order_line_enriched` with optional filters."""
    f = filters or AnalyticsFilter()
    where_sql, params = f.to_sql_conditions(
        date_col="order_date",
        region_col="shipping_region",
        category_col="category",
        status_col="order_status",
    )
    sql = f"""
        SELECT
            order_detail_id, order_id, customer_id, customer_name, customer_gender,
            customer_city, customer_state, customer_region, registration_date,
            order_date, date_key, year, quarter, quarter_label, month, month_name,
            month_short, year_month, is_weekend, order_status, shipping_city,
            shipping_region, product_id, product_name, category, sub_category,
            quantity, unit_price, cost_price, discount,
            line_gross_amount, line_discount_amount, line_net_revenue, line_cost,
            line_profit, is_completed, realized_revenue, realized_cost,
            realized_profit, realized_units
        FROM vw_order_line_enriched
        WHERE {where_sql}
        ORDER BY order_date, order_id, order_detail_id;
    """
    df = run_query(sql, params=params, readonly=True)
    if not df.empty:
        df["order_date"] = pd.to_datetime(df["order_date"])
        df["registration_date"] = pd.to_datetime(df["registration_date"])
        df = _coerce_numeric_columns(
            df,
            [
                "unit_price",
                "cost_price",
                "discount",
                "line_gross_amount",
                "line_discount_amount",
                "line_net_revenue",
                "line_cost",
                "line_profit",
                "realized_revenue",
                "realized_cost",
                "realized_profit",
            ],
        )
    return df


def fetch_orders_summary(filters: AnalyticsFilter | None = None) -> pd.DataFrame:
    """Fetch order-grain records from `vw_sales_performance`."""
    f = filters or AnalyticsFilter()
    where_sql, params = f.to_sql_conditions(
        date_col="order_date",
        region_col="shipping_region",
        category_col=None,
        status_col="order_status",
    )
    sql = f"""
        SELECT *
        FROM vw_sales_performance
        WHERE {where_sql}
        ORDER BY order_date, order_id;
    """
    df = run_query(sql, params=params, readonly=True)
    if not df.empty:
        df["order_date"] = pd.to_datetime(df["order_date"])
        df = _coerce_numeric_columns(
            df, ["order_net_value", "order_cost", "realized_revenue", "realized_profit"]
        )
    return df


def fetch_monthly_revenue_view() -> pd.DataFrame:
    """Fetch pre-aggregated monthly trends and MoM/YoY metrics from `vw_monthly_revenue`."""
    df = run_query("SELECT * FROM vw_monthly_revenue ORDER BY year_month;", readonly=True)
    return _coerce_numeric_columns(
        df,
        [
            "realized_revenue",
            "realized_profit",
            "average_order_value",
            "profit_margin_pct",
            "prev_month_revenue",
            "mom_growth_pct",
            "prev_year_month_revenue",
            "yoy_growth_pct",
            "ytd_running_revenue",
        ],
    )


def fetch_product_performance_view() -> pd.DataFrame:
    """Fetch SKU-level performance metrics from `vw_product_performance`."""
    df = run_query(
        "SELECT * FROM vw_product_performance ORDER BY realized_revenue DESC, product_id;",
        readonly=True,
    )
    return _coerce_numeric_columns(
        df,
        [
            "catalog_price",
            "cost_price",
            "avg_discount_pct",
            "realized_revenue",
            "realized_cost",
            "realized_profit",
            "profit_margin_pct",
        ],
    )


def fetch_customer_performance_view() -> pd.DataFrame:
    """Fetch customer lifetime performance metrics from `vw_customer_performance`."""
    df = run_query(
        "SELECT * FROM vw_customer_performance ORDER BY lifetime_revenue DESC, customer_id;",
        readonly=True,
    )
    if not df.empty:
        df["registration_date"] = pd.to_datetime(df["registration_date"])
        df["first_completed_order_date"] = pd.to_datetime(df["first_completed_order_date"])
        df["last_completed_order_date"] = pd.to_datetime(df["last_completed_order_date"])
    return _coerce_numeric_columns(
        df, ["lifetime_revenue", "lifetime_profit", "avg_order_value", "recency_days"]
    )


def fetch_regional_performance_view() -> pd.DataFrame:
    """Fetch regional & city performance metrics from `vw_regional_performance`."""
    df = run_query(
        "SELECT * FROM vw_regional_performance ORDER BY realized_revenue DESC;",
        readonly=True,
    )
    return _coerce_numeric_columns(
        df, ["realized_revenue", "realized_profit", "profit_margin_pct"]
    )


def fetch_payment_audit_view(filters: AnalyticsFilter | None = None) -> pd.DataFrame:
    """Fetch order-vs-payment reconciliation records from `vw_payment_order_audit`."""
    f = filters or AnalyticsFilter()
    where_sql, params = f.to_sql_conditions(
        date_col="order_date",
        region_col="shipping_region",
        category_col=None,
        status_col="order_status",
    )
    sql = f"""
        SELECT *
        FROM vw_payment_order_audit
        WHERE {where_sql}
        ORDER BY order_date, order_id;
    """
    df = run_query(sql, params=params, readonly=True)
    if not df.empty:
        df["order_date"] = pd.to_datetime(df["order_date"])
    return _coerce_numeric_columns(
        df,
        ["order_net_value", "realized_revenue", "raw_payment_sum", "completed_payment_sum"],
    )


def fetch_raw_table(table_name: str) -> pd.DataFrame:
    """Fetch an entire core table safely (strict allowlist prevents SQL injection)."""
    allowed = {
        "dim_date",
        "customers",
        "products",
        "orders",
        "order_details",
        "payments",
    }
    if table_name not in allowed:
        raise ValueError(f"Unsupported table '{table_name}'. Allowed: {sorted(allowed)}")
    return run_query(f"SELECT * FROM {table_name};", readonly=True)


def fetch_filter_options() -> dict[str, Any]:
    """Retrieve available min/max dates, regions, categories, and order statuses."""
    bounds = run_query(
        "SELECT MIN(order_date) AS min_date, MAX(order_date) AS max_date FROM orders;",
        readonly=True,
    ).iloc[0]
    regions = run_query(
        "SELECT DISTINCT shipping_region FROM orders ORDER BY shipping_region;",
        readonly=True,
    )["shipping_region"].tolist()
    categories = run_query(
        "SELECT DISTINCT category FROM products ORDER BY category;",
        readonly=True,
    )["category"].tolist()
    statuses = run_query(
        "SELECT DISTINCT order_status FROM orders ORDER BY order_status;",
        readonly=True,
    )["order_status"].tolist()
    return {
        "min_date": pd.to_datetime(bounds["min_date"]).date(),
        "max_date": pd.to_datetime(bounds["max_date"]).date(),
        "regions": regions,
        "categories": categories,
        "order_statuses": statuses,
    }
