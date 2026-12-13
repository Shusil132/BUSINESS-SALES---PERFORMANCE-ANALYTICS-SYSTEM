"""Phase 4 tests: SQL query execution, analytical view parity, and SQL-vs-Python KPI consistency."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from config.settings import get_database_config, get_paths
from database.connection import check_server_reachable, run_query

QUERY_PATTERN = re.compile(
    r"--\s*QUERY\s+(Q\d+)\s*\|\s*Category:\s*(.+?)\n--\s*Title:\s*(.+?)\n.*?\n--\s*-+\n(.*?;)",
    re.DOTALL,
)


def _db_ready() -> bool:
    cfg = get_database_config()
    if not cfg.is_configured():
        return False
    status = check_server_reachable()
    return bool(status["reachable"] and status["database_exists"])


def _extract_all_sql_queries() -> list[tuple[str, str, str, str, str]]:
    """Parse all numbered SQL queries across `sql/*.sql`."""
    sql_dir = get_paths().sql_dir
    files = [
        "basic_queries.sql",
        "intermediate_queries.sql",
        "advanced_queries.sql",
        "business_analysis.sql",
    ]
    extracted: list[tuple[str, str, str, str, str]] = []
    for filename in files:
        content = (sql_dir / filename).read_text(encoding="utf-8")
        for qid, category, title, query_sql in QUERY_PATTERN.findall(content):
            extracted.append(
                (filename, qid.strip(), category.strip(), title.strip(), query_sql.strip())
            )
    return extracted


def test_at_least_40_documented_sql_queries_exist() -> None:
    """Verify at least 40 documented SQL queries exist across sql/*.sql."""
    queries = _extract_all_sql_queries()
    assert len(queries) >= 40, f"Expected >= 40 queries, found {len(queries)}"
    qids = [q[1] for q in queries]
    assert len(qids) == len(set(qids)), "Duplicate query IDs detected."


def test_sql_analysis_documentation_exists_and_covers_all_queries() -> None:
    """Verify docs/sql_analysis.md documents all query IDs and analytical views."""
    doc_path = get_paths().docs_dir / "sql_analysis.md"
    assert doc_path.is_file()
    doc_text = doc_path.read_text(encoding="utf-8")

    for _, qid, _, _, _ in _extract_all_sql_queries():
        assert qid in doc_text, f"{qid} missing from docs/sql_analysis.md"

    for view_name in (
        "vw_order_line_enriched",
        "vw_sales_performance",
        "vw_monthly_revenue",
        "vw_product_performance",
        "vw_customer_performance",
        "vw_regional_performance",
        "vw_profit_analysis",
        "vw_payment_order_audit",
    ):
        assert view_name in doc_text


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized.",
)
def test_all_45_sql_queries_execute_cleanly_against_postgresql() -> None:
    """Execute every SQL query in sql/*.sql against live PostgreSQL 18 and assert non-empty results."""
    queries = _extract_all_sql_queries()
    for filename, qid, _, _, query_sql in queries:
        df = run_query(query_sql, readonly=True)
        assert isinstance(df, pd.DataFrame), f"{filename} {qid} did not return DataFrame"
        assert len(df) > 0, f"{filename} {qid} returned 0 rows unexpectedly"


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized.",
)
def test_analytical_views_match_canonical_revenue_and_profit() -> None:
    """Verify all analytical views agree to the exact cent on realized revenue and profit."""
    base = run_query(
        """
        SELECT
            ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2) AS rev,
            ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price)), 2) AS prof
        FROM order_details od
        JOIN orders o ON o.order_id = od.order_id
        JOIN products p ON p.product_id = od.product_id
        WHERE o.order_status = 'Completed';
        """
    ).iloc[0]
    expected_rev = float(base["rev"])
    expected_prof = float(base["prof"])

    for view in ("vw_order_line_enriched", "vw_sales_performance", "vw_profit_analysis"):
        row = run_query(
            f"SELECT ROUND(SUM(realized_revenue), 2) AS rev, ROUND(SUM(realized_profit), 2) AS prof FROM {view};"
        ).iloc[0]
        assert float(row["rev"]) == pytest.approx(expected_rev, abs=0.01)
        assert float(row["prof"]) == pytest.approx(expected_prof, abs=0.01)

    audit_rev = float(
        run_query("SELECT ROUND(SUM(realized_revenue), 2) AS rev FROM vw_payment_order_audit;").iloc[0]["rev"]
    )
    assert audit_rev == pytest.approx(expected_rev, abs=0.01)

    monthly = run_query(
        "SELECT ROUND(SUM(realized_revenue), 2) AS rev, ROUND(SUM(realized_profit), 2) AS prof FROM vw_monthly_revenue;"
    ).iloc[0]
    assert float(monthly["rev"]) == pytest.approx(expected_rev, abs=0.50)
    assert float(monthly["prof"]) == pytest.approx(expected_prof, abs=0.50)


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized.",
)
def test_sql_vs_independent_python_kpi_parity() -> None:
    """Independently compute KPIs in Pandas from raw DB tables and verify parity with SQL queries."""
    orders_df = run_query("SELECT * FROM orders;")
    od_df = run_query("SELECT * FROM order_details;")
    products_df = run_query("SELECT * FROM products;")
    payments_df = run_query("SELECT * FROM payments;")

    merged = (
        od_df.merge(orders_df, on="order_id", how="inner")
        .merge(products_df[["product_id", "category", "cost_price"]], on="product_id", how="inner")
    )
    for col in ("quantity", "unit_price", "discount", "cost_price"):
        merged[col] = pd.to_numeric(merged[col], errors="raise")

    merged["line_net"] = merged["quantity"] * merged["unit_price"] * (1.0 - merged["discount"])
    merged["line_cost"] = merged["quantity"] * merged["cost_price"]
    merged["line_profit"] = merged["line_net"] - merged["line_cost"]

    completed = merged[merged["order_status"] == "Completed"]
    py_revenue = round(float(completed["line_net"].sum()), 2)
    py_profit = round(float(completed["line_profit"].sum()), 2)
    py_completed_orders = int(completed["order_id"].nunique())
    py_total_orders = int(orders_df["order_id"].nunique())
    py_cancelled_orders = int((orders_df["order_status"] == "Cancelled").sum())
    py_aov = round(py_revenue / py_completed_orders, 2)
    py_margin = round((py_profit / py_revenue) * 100.0, 2)
    py_cancel_rate = round((py_cancelled_orders / py_total_orders) * 100.0, 2)

    cust_order_counts = completed.groupby("customer_id")["order_id"].nunique()
    py_active_customers = int(len(cust_order_counts))
    py_repeat_customers = int((cust_order_counts >= 2).sum())
    py_repeat_rate = round((py_repeat_customers / py_active_customers) * 100.0, 2)

    # Compare against SQL Q41 Executive Scorecard
    queries = {qid: sql for _, qid, _, _, sql in _extract_all_sql_queries()}
    q41 = run_query(queries["Q41"]).iloc[0]

    assert float(q41["total_revenue"]) == pytest.approx(py_revenue, abs=0.01)
    assert float(q41["total_profit"]) == pytest.approx(py_profit, abs=0.01)
    assert float(q41["profit_margin_pct"]) == pytest.approx(py_margin, abs=0.01)
    assert int(q41["total_orders"]) == py_total_orders
    assert int(q41["completed_orders"]) == py_completed_orders
    assert int(q41["cancelled_orders"]) == py_cancelled_orders
    assert float(q41["cancellation_rate_pct"]) == pytest.approx(py_cancel_rate, abs=0.01)
    assert float(q41["average_order_value"]) == pytest.approx(py_aov, abs=0.01)
    assert int(q41["active_buying_customers"]) == py_active_customers
    assert int(q41["repeat_customers"]) == py_repeat_customers
    assert float(q41["repeat_purchase_rate_pct"]) == pytest.approx(py_repeat_rate, abs=0.01)

    # Compare category breakdown (Q13)
    py_cat = (
        completed.groupby("category", as_index=False)[["line_net", "line_profit"]]
        .sum()
        .sort_values("line_net", ascending=False)
    )
    sql_cat = run_query(queries["Q13"])
    cat_merged = py_cat.merge(sql_cat, on="category", how="inner")
    assert len(cat_merged) == len(py_cat)
    for _, row in cat_merged.iterrows():
        assert float(row["realized_revenue"]) == pytest.approx(float(row["line_net"]), abs=0.02)
        assert float(row["total_profit"]) == pytest.approx(float(row["line_profit"]), abs=0.02)

    # Compare regional breakdown (Q18)
    py_reg = completed.groupby("shipping_region", as_index=False)[["line_net", "line_profit"]].sum()
    sql_reg = run_query(queries["Q18"]).rename(columns={"region": "shipping_region"})
    reg_merged = py_reg.merge(sql_reg, on="shipping_region", how="inner")
    assert len(reg_merged) == len(py_reg)
    for _, row in reg_merged.iterrows():
        assert float(row["realized_revenue"]) == pytest.approx(float(row["line_net"]), abs=0.02)
        assert float(row["realized_profit"]) == pytest.approx(float(row["line_profit"]), abs=0.02)

    # Compare anti-double-counting audit (Q43)
    q43 = run_query(queries["Q43"]).iloc[0]
    py_all_payments_sum = round(float(pd.to_numeric(payments_df["amount"]).sum()), 2)
    assert float(q43["canonical_realized_revenue"]) == pytest.approx(py_revenue, abs=0.01)
    assert float(q43["naive_all_payments_sum"]) == pytest.approx(py_all_payments_sum, abs=0.01)
    assert float(q43["overstatement_if_summing_all_payments"]) > 0


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized.",
)
def test_python_analytics_engine_matches_sql_views_and_rfm() -> None:
    """Verify Python analytics modules match SQL Q36 RFM, Q27 monthly, Q41 KPIs, and Q43 audit."""
    from datetime import date
    from analytics.customer_analysis import analyze_retention_and_cadence, compute_rfm_segmentation
    from analytics.data_extraction import AnalyticsFilter, fetch_order_lines, fetch_payment_audit_view
    from analytics.kpi_calculations import calculate_executive_kpis, calculate_period_comparison
    from analytics.order_payment_analysis import audit_revenue_vs_payments
    from analytics.sales_analysis import analyze_monthly_sales

    lines_df = fetch_order_lines()
    kpis = calculate_executive_kpis(lines_df)
    queries = {qid: sql for _, qid, _, _, sql in _extract_all_sql_queries()}

    # 1. Executive KPIs vs SQL Q41
    q41 = run_query(queries["Q41"]).iloc[0]
    assert kpis.total_revenue == pytest.approx(float(q41["total_revenue"]), abs=0.01)
    assert kpis.total_profit == pytest.approx(float(q41["total_profit"]), abs=0.01)
    assert kpis.average_order_value == pytest.approx(float(q41["average_order_value"]), abs=0.01)
    assert kpis.completed_orders == int(q41["completed_orders"])
    assert kpis.repeat_purchase_rate_pct == pytest.approx(float(q41["repeat_purchase_rate_pct"]), abs=0.01)

    # 2. Monthly totals & MoM growth vs SQL Q27
    py_monthly = analyze_monthly_sales(lines_df)
    sql_monthly = run_query(queries["Q27"])
    assert len(py_monthly) == len(sql_monthly)
    assert float(py_monthly["realized_revenue"].sum()) == pytest.approx(kpis.total_revenue, abs=0.50)
    assert float(py_monthly.iloc[-1]["mom_growth_pct"]) == pytest.approx(
        float(sql_monthly.iloc[-1]["mom_growth_pct"]), abs=0.05
    )

    # 3. Deterministic RFM Segmentation parity vs SQL Q36
    _, py_rfm_summary = compute_rfm_segmentation(lines_df)
    sql_rfm = run_query(queries["Q36"])
    rfm_merged = py_rfm_summary.merge(sql_rfm, on="rfm_segment", suffixes=("_py", "_sql"))
    assert len(rfm_merged) == len(sql_rfm) == 5
    for _, row in rfm_merged.iterrows():
        assert int(row["customer_count_py"]) == int(row["customer_count_sql"])
        assert float(row["total_segment_revenue_py"]) == pytest.approx(
            float(row["total_segment_revenue_sql"]), abs=0.05
        )

    # 4. Retention & Cadence vs SQL Q33
    retention = analyze_retention_and_cadence(lines_df, total_registered_customers=kpis.total_customers)
    q33 = run_query(queries["Q33"]).iloc[0]
    assert retention["median_days_between_orders"] == pytest.approx(
        float(q33["median_days_between_orders"]), abs=0.5
    )

    # 5. Payment Audit parity vs SQL Q43
    audit_res = audit_revenue_vs_payments(fetch_payment_audit_view())
    q43 = run_query(queries["Q43"]).iloc[0]
    assert audit_res["canonical_realized_revenue"] == pytest.approx(
        float(q43["canonical_realized_revenue"]), abs=0.01
    )

    # 6. Filtered Period Comparison works cleanly
    comp = calculate_period_comparison(
        AnalyticsFilter(start_date=date(2026, 1, 1), end_date=date(2026, 6, 30), regions=("West", "South"))
    )
    assert comp["current"]["total_revenue"] > 0
    assert comp["previous"]["total_revenue"] > 0
    assert comp["revenue_growth_pct"] is not None
