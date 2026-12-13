"""Exploratory Data Analysis (EDA) module across live PostgreSQL tables."""

from __future__ import annotations

from typing import Any

import pandas as pd

from analytics.data_extraction import fetch_order_lines, fetch_raw_table
from analytics.statistical_analysis import compute_correlation_matrix, compute_descriptive_statistics


def inspect_table_profile(df: pd.DataFrame, table_name: str) -> dict[str, Any]:
    """Profile shape, missing values, duplicates, dtypes, and memory usage for a DataFrame."""
    missing_counts = {str(col): int(df[col].isna().sum()) for col in df.columns}
    return {
        "table_name": table_name,
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "duplicate_rows": int(df.duplicated().sum()),
        "total_missing_cells": int(sum(missing_counts.values())),
        "missing_by_column": missing_counts,
        "dtypes": {str(col): str(dtype) for col, dtype in df.dtypes.items()},
    }


def run_exploratory_data_analysis(lines_df: pd.DataFrame | None = None) -> dict[str, Any]:
    """Run comprehensive business-oriented EDA across all 5 PostgreSQL core tables & order lines."""
    core_tables = {
        name: fetch_raw_table(name)
        for name in ("customers", "products", "orders", "order_details", "payments")
    }
    table_profiles = [inspect_table_profile(df, name) for name, df in core_tables.items()]

    if lines_df is None:
        lines_df = fetch_order_lines()

    completed = lines_df[lines_df["order_status"] == "Completed"]
    numeric_distributions = pd.DataFrame(
        [
            compute_descriptive_statistics(completed["line_net_revenue"], "Line Net Revenue ($)"),
            compute_descriptive_statistics(completed["line_profit"], "Line Profit ($)"),
            compute_descriptive_statistics(completed["quantity"], "Quantity"),
            compute_descriptive_statistics(completed["unit_price"], "Unit Price ($)"),
            compute_descriptive_statistics(completed["discount"] * 100.0, "Discount (%)"),
        ]
    )

    categorical_summaries = {
        "order_status": core_tables["orders"]["order_status"].value_counts().to_dict(),
        "shipping_region": core_tables["orders"]["shipping_region"].value_counts().to_dict(),
        "product_category": core_tables["products"]["category"].value_counts().to_dict(),
        "customer_gender": core_tables["customers"]["gender"].value_counts().to_dict(),
        "payment_method": core_tables["payments"]["payment_method"].value_counts().to_dict(),
        "payment_status": core_tables["payments"]["payment_status"].value_counts().to_dict(),
    }

    correlation_matrix = compute_correlation_matrix(lines_df)

    return {
        "table_profiles": table_profiles,
        "numeric_distributions": numeric_distributions,
        "categorical_summaries": categorical_summaries,
        "correlation_matrix": correlation_matrix,
        "date_span": {
            "min_order_date": str(lines_df["order_date"].min().date()) if not lines_df.empty else None,
            "max_order_date": str(lines_df["order_date"].max().date()) if not lines_df.empty else None,
        },
    }
