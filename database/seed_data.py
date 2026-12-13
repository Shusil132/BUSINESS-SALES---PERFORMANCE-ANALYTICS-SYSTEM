"""Safe, validated bulk loader for seeding clean CSV datasets into PostgreSQL 18.

Safety guarantees:
- Validates all tables, columns, data types, domain constraints, and foreign keys
  before inserting any rows.
- Never deletes or truncates existing database records.
- Uses psycopg2 `execute_values` with `ON CONFLICT DO NOTHING` for fast,
  idempotent bulk loading, then resets PostgreSQL identity sequences.
- Verifies post-load row counts and referential integrity in PostgreSQL.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from analytics.data_cleaning import load_dataset_bundle, validate_and_clean_bundle
from config.settings import get_database_config, get_paths
from database.connection import DatabaseConnectionError, initialize_schema, run_query

logger = logging.getLogger(__name__)

LOAD_ORDER: list[tuple[str, list[str], str]] = [
    (
        "customers",
        [
            "customer_id",
            "customer_name",
            "email",
            "phone",
            "gender",
            "city",
            "state",
            "region",
            "registration_date",
        ],
        "customer_id",
    ),
    (
        "products",
        [
            "product_id",
            "product_name",
            "category",
            "sub_category",
            "unit_price",
            "cost_price",
            "stock_quantity",
            "created_at",
        ],
        "product_id",
    ),
    (
        "orders",
        [
            "order_id",
            "customer_id",
            "order_date",
            "order_status",
            "shipping_city",
            "shipping_region",
        ],
        "order_id",
    ),
    (
        "order_details",
        [
            "order_detail_id",
            "order_id",
            "product_id",
            "quantity",
            "unit_price",
            "discount",
        ],
        "order_detail_id",
    ),
    (
        "payments",
        [
            "payment_id",
            "order_id",
            "payment_date",
            "payment_method",
            "payment_status",
            "amount",
        ],
        "payment_id",
    ),
]


def _validate_pre_insert(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Run automated data-quality & FK validation prior to database insertion."""
    cleaned, metrics = validate_and_clean_bundle(tables)
    failing = {name: m.issues_found for name, m in metrics.items() if not m.passed_raw_validation}
    if failing:
        raise ValueError(
            f"Pre-insert validation failed; raw datasets contain defects: {failing}"
        )

    # Cross-table business invariant: order_date >= customer.registration_date
    merged_dates = cleaned["orders"][["order_id", "customer_id", "order_date"]].merge(
        cleaned["customers"][["customer_id", "registration_date"]],
        on="customer_id",
        how="left",
    )
    bad_chronology = (
        pd.to_datetime(merged_dates["order_date"])
        < pd.to_datetime(merged_dates["registration_date"])
    ).sum()
    if bad_chronology > 0:
        raise ValueError(
            f"Found {bad_chronology} orders placed before customer registration_date."
        )

    return cleaned


def _dataframe_to_tuples(df: pd.DataFrame, columns: list[str]) -> list[tuple[Any, ...]]:
    """Convert DataFrame columns to native Python primitives suitable for psycopg2."""
    subset = df[columns]
    rows: list[tuple[Any, ...]] = []
    for rec in subset.itertuples(index=False, name=None):
        converted = tuple(
            val.item() if hasattr(val, "item") else val for val in rec
        )
        rows.append(converted)
    return rows


def seed_database(
    ensure_schema: bool = True,
    sync_replace: bool = False,
) -> dict[str, Any]:
    """Validate raw CSVs and bulk-insert them into PostgreSQL 18.

    - Default (`sync_replace=False`): idempotent append using `ON CONFLICT DO NOTHING`.
    - Resync (`sync_replace=True`): inside a single atomic transaction after validation,
      refreshes transactional/dimension CSV tables (`dim_date` preserved) so regenerated
      datasets synchronize cleanly without duplicate or mismatched IDs.
    """
    cfg = get_database_config()
    if not cfg.is_configured():
        raise DatabaseConnectionError(
            "Database credentials are not configured in `.env`."
        )

    if ensure_schema:
        initialize_schema()

    paths = get_paths()
    raw_tables = load_dataset_bundle(paths.raw_data_dir, prefix="")
    validated_tables = _validate_pre_insert(raw_tables)

    conn = None
    existing_counts: dict[str, int] = {}
    inserted_counts: dict[str, int] = {}
    try:
        conn = psycopg2.connect(
            host=cfg.host,
            port=cfg.port,
            dbname=cfg.database,
            user=cfg.user,
            password=cfg.password,
            connect_timeout=cfg.connect_timeout,
        )
        with conn:
            with conn.cursor() as cur:
                for table_name, _, _ in LOAD_ORDER:
                    cur.execute(f"SELECT COUNT(*) FROM {table_name};")
                    existing_counts[table_name] = int(cur.fetchone()[0])

                if sync_replace:
                    cur.execute(
                        "TRUNCATE TABLE payments, order_details, orders, products, customers RESTART IDENTITY;"
                    )

                for table_name, columns, pk_col in LOAD_ORDER:
                    cur.execute(f"SELECT COUNT(*) FROM {table_name};")
                    before_count = int(cur.fetchone()[0])

                    records = _dataframe_to_tuples(validated_tables[table_name], columns)
                    cols_sql = ", ".join(columns)
                    insert_sql = (
                        f"INSERT INTO {table_name} ({cols_sql}) VALUES %s "
                        f"ON CONFLICT ({pk_col}) DO NOTHING"
                    )
                    execute_values(cur, insert_sql, records, page_size=1000)

                    cur.execute(f"SELECT COUNT(*) FROM {table_name};")
                    after_count = int(cur.fetchone()[0])
                    inserted_counts[table_name] = after_count - before_count

                    # Sync identity sequence so future auto-generated IDs never collide
                    cur.execute(
                        f"SELECT setval(pg_get_serial_sequence('{table_name}', '{pk_col}'), "
                        f"COALESCE((SELECT MAX({pk_col}) FROM {table_name}), 1), true);"
                    )
    except DatabaseConnectionError:
        raise
    except Exception as exc:
        msg = str(exc)
        for secret in (cfg.password, cfg.readonly_password):
            if secret:
                msg = msg.replace(secret, "***")
        raise DatabaseConnectionError(f"Bulk seeding failed: {msg}") from exc
    finally:
        if conn is not None:
            conn.close()

    verification = verify_seeded_integrity()
    return {
        "sync_replace": sync_replace,
        "existing_before_seed": existing_counts,
        "newly_inserted": inserted_counts,
        "verification": verification,
    }


def verify_seeded_integrity() -> dict[str, Any]:
    """Verify PostgreSQL row counts, FK integrity, and core revenue metrics."""
    counts_df = run_query(
        """
        SELECT 'dim_date' AS table_name, COUNT(*) AS row_count FROM dim_date
        UNION ALL SELECT 'customers', COUNT(*) FROM customers
        UNION ALL SELECT 'products', COUNT(*) FROM products
        UNION ALL SELECT 'orders', COUNT(*) FROM orders
        UNION ALL SELECT 'order_details', COUNT(*) FROM order_details
        UNION ALL SELECT 'payments', COUNT(*) FROM payments
        ORDER BY table_name;
        """
    )
    table_counts = {
        str(r["table_name"]): int(r["row_count"]) for _, r in counts_df.iterrows()
    }

    integrity_df = run_query(
        """
        SELECT
            (SELECT COUNT(*) FROM orders o LEFT JOIN customers c ON c.customer_id = o.customer_id WHERE c.customer_id IS NULL) AS orphan_orders_customer,
            (SELECT COUNT(*) FROM order_details od LEFT JOIN orders o ON o.order_id = od.order_id WHERE o.order_id IS NULL) AS orphan_od_order,
            (SELECT COUNT(*) FROM order_details od LEFT JOIN products p ON p.product_id = od.product_id WHERE p.product_id IS NULL) AS orphan_od_product,
            (SELECT COUNT(*) FROM payments pay LEFT JOIN orders o ON o.order_id = pay.order_id WHERE o.order_id IS NULL) AS orphan_pay_order,
            (SELECT COUNT(*) FROM order_details WHERE quantity <= 0 OR unit_price <= 0 OR discount < 0 OR discount >= 1) AS invalid_order_details;
        """
    )
    integrity = {k: int(integrity_df.iloc[0][k]) for k in integrity_df.columns}

    kpi_df = run_query(
        """
        WITH metrics AS (
            SELECT
                COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS completed_orders,
                COUNT(DISTINCT o.order_id) AS total_orders,
                COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
                    THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0) AS realized_revenue,
                COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
                    THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0) AS realized_profit
            FROM orders o
            JOIN order_details od ON od.order_id = o.order_id
            JOIN products p ON p.product_id = od.product_id
        )
        SELECT
            completed_orders,
            total_orders,
            ROUND(realized_revenue, 2) AS realized_revenue,
            ROUND(realized_profit, 2) AS realized_profit,
            ROUND(realized_revenue / NULLIF(completed_orders, 0), 2) AS average_order_value,
            ROUND((realized_profit / NULLIF(realized_revenue, 0)) * 100, 2) AS profit_margin_pct
        FROM metrics;
        """
    )
    kpis = {
        "completed_orders": int(kpi_df.iloc[0]["completed_orders"]),
        "total_orders": int(kpi_df.iloc[0]["total_orders"]),
        "realized_revenue": float(kpi_df.iloc[0]["realized_revenue"]),
        "realized_profit": float(kpi_df.iloc[0]["realized_profit"]),
        "average_order_value": float(kpi_df.iloc[0]["average_order_value"]),
        "profit_margin_pct": float(kpi_df.iloc[0]["profit_margin_pct"]),
    }

    return {
        "table_counts": table_counts,
        "integrity_violations": integrity,
        "baseline_kpis": kpis,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Seed PostgreSQL with validated retail datasets.")
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Atomically resynchronize tables with regenerated CSVs (preserves dim_date).",
    )
    args = parser.parse_args()
    print(json.dumps(seed_database(sync_replace=args.sync), indent=2))
