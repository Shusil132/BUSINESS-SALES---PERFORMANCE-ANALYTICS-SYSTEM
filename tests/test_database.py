"""Phase 2 tests for PostgreSQL schema, connectivity, constraints, and relationships."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from config.settings import get_database_config, get_paths
from database.connection import (
    DatabaseConnectionError,
    check_server_reachable,
    get_connection,
    run_query,
)


def _db_ready() -> bool:
    """Return True only when `.env` is configured and business_sales_db is reachable."""
    cfg = get_database_config()
    if not cfg.is_configured():
        return False
    status = check_server_reachable()
    return bool(status["reachable"] and status["database_exists"])


def test_schema_sql_contains_all_tables_and_constraints() -> None:
    """Verify schema.sql defines dim_date, all 5 core tables, FKs, and CHECK constraints."""
    schema_path = get_paths().database_dir / "schema.sql"
    assert schema_path.is_file()
    sql_text = schema_path.read_text(encoding="utf-8")

    for table in ("dim_date", "customers", "products", "orders", "order_details", "payments"):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in sql_text

    for fk in (
        "fk_orders_customer",
        "fk_orders_date",
        "fk_order_details_order",
        "fk_order_details_product",
        "fk_payments_order",
    ):
        assert fk in sql_text

    assert "CHECK (unit_price > 0)" in sql_text
    assert "CHECK (cost_price >= 0)" in sql_text
    assert "CHECK (quantity > 0)" in sql_text
    assert "CHECK (discount >= 0 AND discount < 1)" in sql_text
    assert "CHECK (amount >= 0)" in sql_text


def test_er_diagram_exists_and_documents_all_entities() -> None:
    """Verify Mermaid ER diagram covers all entities and revenue standards."""
    er_path = get_paths().docs_dir / "er_diagram.md"
    assert er_path.is_file()
    content = er_path.read_text(encoding="utf-8")
    assert "```mermaid" in content
    assert "erDiagram" in content
    for entity in ("DIM_DATE", "CUSTOMERS", "PRODUCTS", "ORDERS", "ORDER_DETAILS", "PAYMENTS"):
        assert entity in content


def test_error_sanitization_never_leaks_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure failed connection messages never expose DB_PASSWORD."""
    from config.settings import clear_config_caches
    from database.connection import dispose_engines

    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_PORT", "59999")
    monkeypatch.setenv("DB_NAME", "nonexistent_db")
    monkeypatch.setenv("DB_USER", "postgres")
    monkeypatch.setenv("DB_PASSWORD", "SuperSecret123!")
    clear_config_caches()
    dispose_engines()

    status = check_server_reachable()
    assert status["reachable"] is False
    assert "SuperSecret123!" not in (status["error"] or "")

    clear_config_caches()
    dispose_engines()


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_database_tables_exist() -> None:
    """Verify all 6 tables exist in PostgreSQL `business_sales_db`."""
    df = run_query(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_type = 'BASE TABLE'
        ORDER BY table_name;
        """
    )
    tables = set(df["table_name"].tolist())
    assert {"dim_date", "customers", "products", "orders", "order_details", "payments"}.issubset(
        tables
    )


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_dim_date_populated() -> None:
    """Verify dim_date covers 2020-2030 with valid date attributes."""
    df = run_query(
        "SELECT COUNT(*) AS cnt, MIN(full_date) AS min_d, MAX(full_date) AS max_d FROM dim_date;"
    )
    assert int(df.iloc[0]["cnt"]) >= 4018
    assert str(df.iloc[0]["min_d"]) == "2020-01-01"
    assert str(df.iloc[0]["max_d"]) == "2030-12-31"


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_foreign_key_and_check_constraints_enforced() -> None:
    """Verify PostgreSQL enforces FK integrity and rejects negative prices/quantities inside rolled-back tx."""
    from sqlalchemy.exc import IntegrityError

    with get_connection(readonly=False) as conn:
        # Roll back test probes via savepoint so no test data persists
        sp = conn.begin_nested()
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO products (product_name, category, sub_category, unit_price, cost_price, stock_quantity)
                    VALUES ('Invalid Negative Price', 'Test', 'Test', -10.00, 5.00, 1);
                    """
                )
            )
        sp.rollback()

        sp2 = conn.begin_nested()
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO orders (customer_id, order_date, order_status, shipping_city, shipping_region)
                    VALUES (-999999, '2025-01-15', 'Completed', 'Mumbai', 'West');
                    """
                )
            )
        sp2.rollback()


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_readonly_transaction_blocks_writes() -> None:
    """Verify readonly connection rejects INSERT/UPDATE/DELETE statements."""
    with pytest.raises(DatabaseConnectionError):
        with get_connection(readonly=True) as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO products (product_name, category, sub_category, unit_price, cost_price, stock_quantity)
                    VALUES ('Should Fail ReadOnly', 'Test', 'Test', 10.00, 5.00, 1);
                    """
                )
            )


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_connection_succeeds_and_pool_works() -> None:
    """Verify test_connection() succeeds and SQLAlchemy QueuePool serves connections cleanly."""
    from sqlalchemy.pool import QueuePool
    from database.connection import get_engine, test_connection

    ok, msg = test_connection(readonly=True)
    assert ok is True
    assert "business_sales_db" in msg

    engine = get_engine(readonly=True)
    assert isinstance(engine.pool, QueuePool)
    with engine.connect() as c1, engine.connect() as c2:
        assert c1.execute(text("SELECT 1")).scalar_one() == 1
        assert c2.execute(text("SELECT 2")).scalar_one() == 2


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_indexes_and_constraints_present() -> None:
    """Verify all expected performance indexes and key constraints exist in PostgreSQL."""
    idx_df = run_query(
        "SELECT indexname FROM pg_indexes WHERE schemaname = 'public';"
    )
    index_names = set(idx_df["indexname"].tolist())
    expected_indexes = {
        "dim_date_pkey",
        "dim_date_full_date_key",
        "idx_dim_date_year_month",
        "customers_pkey",
        "customers_email_key",
        "idx_customers_region",
        "idx_customers_reg_date",
        "products_pkey",
        "idx_products_category",
        "orders_pkey",
        "idx_orders_customer_id",
        "idx_orders_order_date",
        "idx_orders_status",
        "idx_orders_region",
        "order_details_pkey",
        "idx_od_order_id",
        "idx_od_product_id",
        "payments_pkey",
        "idx_payments_order_id",
        "idx_payments_status",
        "idx_payments_method",
    }
    assert expected_indexes.issubset(index_names)


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_unique_email_and_revenue_logic_with_rollback() -> None:
    """Verify UNIQUE email, quantity/discount checks, and Completed-only revenue logic."""
    from sqlalchemy.exc import IntegrityError
    from database.connection import get_engine

    engine = get_engine(readonly=False)
    conn = engine.connect()
    trans = conn.begin()
    try:
        cust_id = conn.execute(
            text(
                """
                INSERT INTO customers (customer_name, email, phone, gender, city, state, region, registration_date)
                VALUES ('Test Buyer', 'test.buyer.phase2@example.com', '+91-9000000000', 'Female', 'Mumbai', 'Maharashtra', 'West', '2025-01-01')
                RETURNING customer_id;
                """
            )
        ).scalar_one()

        # Duplicate email must fail
        sp_dup = conn.begin_nested()
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO customers (customer_name, email, phone, gender, city, state, region, registration_date)
                    VALUES ('Dup Buyer', 'test.buyer.phase2@example.com', '+91-9000000001', 'Male', 'Pune', 'Maharashtra', 'West', '2025-01-02');
                    """
                )
            )
        sp_dup.rollback()

        prod_id = conn.execute(
            text(
                """
                INSERT INTO products (product_name, category, sub_category, unit_price, cost_price, stock_quantity)
                VALUES ('Test Laptop', 'Electronics', 'Laptops', 1000.00, 600.00, 20)
                RETURNING product_id;
                """
            )
        ).scalar_one()

        completed_order_id = conn.execute(
            text(
                """
                INSERT INTO orders (customer_id, order_date, order_status, shipping_city, shipping_region)
                VALUES (:cid, '2025-02-10', 'Completed', 'Mumbai', 'West')
                RETURNING order_id;
                """
            ),
            {"cid": cust_id},
        ).scalar_one()

        cancelled_order_id = conn.execute(
            text(
                """
                INSERT INTO orders (customer_id, order_date, order_status, shipping_city, shipping_region)
                VALUES (:cid, '2025-02-11', 'Cancelled', 'Mumbai', 'West')
                RETURNING order_id;
                """
            ),
            {"cid": cust_id},
        ).scalar_one()

        # Invalid quantity (<= 0) and invalid discount (>= 1) must fail
        sp_qty = conn.begin_nested()
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO order_details (order_id, product_id, quantity, unit_price, discount)
                    VALUES (:oid, :pid, 0, 1000.00, 0.10);
                    """
                ),
                {"oid": completed_order_id, "pid": prod_id},
            )
        sp_qty.rollback()

        sp_disc = conn.begin_nested()
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    """
                    INSERT INTO order_details (order_id, product_id, quantity, unit_price, discount)
                    VALUES (:oid, :pid, 1, 1000.00, 1.00);
                    """
                ),
                {"oid": completed_order_id, "pid": prod_id},
            )
        sp_disc.rollback()

        # Completed line: qty=2, unit_price=1000, discount=0.10 => Net Rev = 1800, Cost = 1200, Profit = 600
        conn.execute(
            text(
                """
                INSERT INTO order_details (order_id, product_id, quantity, unit_price, discount)
                VALUES
                    (:coid, :pid, 2, 1000.00, 0.10),
                    (:xoid, :pid, 5, 1000.00, 0.00);
                """
            ),
            {"coid": completed_order_id, "xoid": cancelled_order_id, "pid": prod_id},
        )

        # Two payment records (Failed + Completed) to verify payments are NOT summed as revenue
        conn.execute(
            text(
                """
                INSERT INTO payments (order_id, payment_date, payment_method, payment_status, amount)
                VALUES
                    (:coid, '2025-02-10', 'Credit Card', 'Failed', 1800.00),
                    (:coid, '2025-02-10', 'Credit Card', 'Completed', 1800.00);
                """
            ),
            {"coid": completed_order_id},
        )

        row = conn.execute(
            text(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
                        THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0) AS realized_revenue,
                    COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
                        THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0) AS realized_profit
                FROM order_details od
                JOIN orders o ON o.order_id = od.order_id
                JOIN products p ON p.product_id = od.product_id
                WHERE o.customer_id = :cid;
                """
            ),
            {"cid": cust_id},
        ).mappings().one()

        assert float(row["realized_revenue"]) == pytest.approx(1800.00)
        assert float(row["realized_profit"]) == pytest.approx(600.00)
    finally:
        trans.rollback()
        conn.close()


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_seeded_counts_match_csvs() -> None:
    """Verify PostgreSQL seeded row counts match data/raw/*.csv exactly."""
    import pandas as pd
    from database.seed_data import verify_seeded_integrity

    raw_dir = get_paths().raw_data_dir
    verification = verify_seeded_integrity()
    counts = verification["table_counts"]

    assert counts["customers"] == len(pd.read_csv(raw_dir / "customers.csv")) >= 1000
    assert counts["products"] == len(pd.read_csv(raw_dir / "products.csv")) >= 100
    assert counts["orders"] == len(pd.read_csv(raw_dir / "orders.csv")) >= 10000
    assert counts["order_details"] == len(pd.read_csv(raw_dir / "order_details.csv")) >= 20000
    assert counts["payments"] == len(pd.read_csv(raw_dir / "payments.csv")) >= 10000
    assert counts["dim_date"] >= 4018


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_seeded_integrity_zero_violations() -> None:
    """Verify seeded database has zero orphaned FKs, zero invalid lines, and valid KPIs."""
    from database.seed_data import verify_seeded_integrity

    verification = verify_seeded_integrity()
    for key, val in verification["integrity_violations"].items():
        assert val == 0, f"Integrity violation for {key}: {val}"

    kpis = verification["baseline_kpis"]
    assert kpis["completed_orders"] > 0
    assert kpis["realized_revenue"] > kpis["realized_profit"] > 0


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized yet.",
)
def test_live_seed_database_is_idempotent() -> None:
    """Verify re-running seed_database does not delete or duplicate existing records."""
    from database.seed_data import seed_database

    res = seed_database(ensure_schema=False)
    for table, count in res["newly_inserted"].items():
        assert count == 0, f"Expected 0 new rows on idempotent re-seed for {table}, got {count}"
    for table, count in res["existing_before_seed"].items():
        assert count > 0


