"""Phase 3 tests for synthetic dataset generation, data-quality validation, and cleaning."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from analytics.data_cleaning import (
    load_dataset_bundle,
    run_quality_pipeline,
    save_processed_bundle,
    validate_and_clean_bundle,
)
from config.settings import get_paths
from database.generate_datasets import generate_all_datasets


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_clean_raw_datasets_meet_minimum_row_requirements() -> None:
    """Verify clean raw CSV datasets exist and exceed required minimum counts."""
    raw_dir = get_paths().raw_data_dir
    customers = pd.read_csv(raw_dir / "customers.csv")
    products = pd.read_csv(raw_dir / "products.csv")
    orders = pd.read_csv(raw_dir / "orders.csv")
    order_details = pd.read_csv(raw_dir / "order_details.csv")
    payments = pd.read_csv(raw_dir / "payments.csv")

    assert len(customers) >= 1000
    assert len(products) >= 100
    assert len(orders) >= 10000
    assert len(order_details) >= 20000
    assert len(payments) >= len(orders)


def test_dataset_generation_is_reproducible_with_seed_42() -> None:
    """Verify generating twice with seed=42 produces byte-identical raw CSVs."""
    raw_dir = get_paths().raw_data_dir
    before_hashes = {
        name: _file_sha256(raw_dir / name)
        for name in ("customers.csv", "products.csv", "orders.csv", "order_details.csv", "payments.csv")
    }

    generate_all_datasets(seed=42)

    after_hashes = {
        name: _file_sha256(raw_dir / name)
        for name in ("customers.csv", "products.csv", "orders.csv", "order_details.csv", "payments.csv")
    }
    assert before_hashes == after_hashes


def test_raw_datasets_pass_validation_with_zero_defects() -> None:
    """Confirm primary clean raw CSVs have zero missing, duplicate, date, numeric, or FK defects."""
    raw_bundle = load_dataset_bundle(get_paths().raw_data_dir, prefix="")
    cleaned, metrics = validate_and_clean_bundle(raw_bundle)

    for table_name, m in metrics.items():
        assert m.passed_raw_validation is True, f"Unexpected issues in {table_name}: {m}"
        assert m.raw_rows == m.clean_rows
        assert len(cleaned[table_name]) == m.raw_rows


def test_dirty_dataset_defects_detected_and_cleaned_without_modifying_raw() -> None:
    """Verify dirty dataset defects are detected, cleaned to data/processed/, and raw files stay untouched."""
    paths = get_paths()
    dirty_hashes_before = {
        p.name: _file_sha256(p) for p in paths.dirty_data_dir.glob("*.csv")
    }
    raw_hashes_before = {
        p.name: _file_sha256(p) for p in paths.raw_data_dir.glob("*.csv")
    }

    result = run_quality_pipeline()
    dirty_metrics = result["dirty_metrics"]

    assert dirty_metrics["customers"]["issues_found"] > 0
    assert dirty_metrics["products"]["issues_found"] > 0
    assert dirty_metrics["orders"]["issues_found"] > 0
    assert dirty_metrics["order_details"]["issues_found"] > 0
    assert dirty_metrics["payments"]["issues_found"] > 0

    # Cleaned outputs must pass validation cleanly and preserve non-empty rows
    cleaned_dirty = load_dataset_bundle(paths.processed_data_dir / "dirty_cleaned", prefix="")
    _, recheck_metrics = validate_and_clean_bundle(cleaned_dirty)
    for table_name, m in recheck_metrics.items():
        assert m.clean_rows > 0
        assert m.passed_raw_validation is True, f"Post-cleaning check failed for {table_name}"

    # Verify quality reports were generated
    assert (paths.processed_data_dir / "dirty_cleaned" / "data_quality_report.json").is_file()
    assert (paths.processed_data_dir / "dirty_cleaned" / "data_quality_report.md").is_file()
    report_data = json.loads(
        (paths.processed_data_dir / "dirty_cleaned" / "data_quality_report.json").read_text(
            encoding="utf-8"
        )
    )
    assert report_data["orders"]["orphaned_foreign_keys"] > 0

    # Verify raw and dirty raw files were NEVER modified
    dirty_hashes_after = {
        p.name: _file_sha256(p) for p in paths.dirty_data_dir.glob("*.csv")
    }
    raw_hashes_after = {
        p.name: _file_sha256(p) for p in paths.raw_data_dir.glob("*.csv")
    }
    assert dirty_hashes_before == dirty_hashes_after
    assert raw_hashes_before == raw_hashes_after


def test_save_processed_bundle_refuses_to_overwrite_raw_dir() -> None:
    """Safety check: save_processed_bundle must refuse writing inside data/raw/."""
    import pytest

    paths = get_paths()
    raw_bundle = load_dataset_bundle(paths.raw_data_dir, prefix="")
    cleaned, metrics = validate_and_clean_bundle(raw_bundle)

    with pytest.raises(ValueError, match="data/raw"):
        save_processed_bundle(cleaned, metrics, paths.raw_data_dir)


def test_data_dictionary_documents_all_tables_and_columns() -> None:
    """Verify DATA_DICTIONARY.md documents every table and key column."""
    dd_path = get_paths().data_dir / "DATA_DICTIONARY.md"
    assert dd_path.is_file()
    text = dd_path.read_text(encoding="utf-8")
    for token in (
        "dim_date",
        "customers",
        "products",
        "orders",
        "order_details",
        "payments",
        "discount",
        "Realized Revenue",
    ):
        assert token in text


def test_phase5_analytics_modules_stats_insights_and_exports() -> None:
    """Verify EDA, product/statistical/insight engines, charts, and report exports."""
    from analytics.data_extraction import fetch_order_lines, fetch_raw_table
    from analytics.eda import run_exploratory_data_analysis
    from analytics.insights import generate_dynamic_insights
    from analytics.product_analysis import (
        analyze_product_performance,
        compute_pareto_80_20,
        detect_declining_products,
    )
    from analytics.report_generator import dataframe_to_csv_bytes, dataframes_to_excel_bytes
    from analytics.statistical_analysis import run_full_statistical_suite
    from config.settings import get_database_config
    from database.connection import check_server_reachable

    cfg = get_database_config()
    status = check_server_reachable()
    if not (cfg.is_configured() and status["reachable"] and status["database_exists"]):
        return

    paths = get_paths()
    lines_df = fetch_order_lines()
    products_df = fetch_raw_table("products")

    # Product performance & declining products
    prod_perf = analyze_product_performance(lines_df, products_df)
    assert len(prod_perf) == 120
    declining = detect_declining_products(lines_df)
    assert len(declining) > 0
    pareto = compute_pareto_80_20(prod_perf)
    assert float(pareto["cumulative_revenue_pct"].iloc[-1]) == 100.0

    # EDA
    eda = run_exploratory_data_analysis(lines_df)
    assert len(eda["table_profiles"]) == 5
    for prof in eda["table_profiles"]:
        assert prof["total_missing_cells"] == 0
        assert prof["duplicate_rows"] == 0

    # Statistical suite
    stats_res = run_full_statistical_suite(lines_df)
    assert not stats_res["descriptive_statistics"].empty
    assert not stats_res["correlation_matrix"].empty
    assert len(stats_res["hypothesis_tests"]) >= 3
    for test_item in stats_res["hypothesis_tests"]:
        assert 0.0 <= test_item["p_value"] <= 1.0
        assert len(test_item["business_interpretation"]) > 20

    # Dynamic Insights
    insights = generate_dynamic_insights(lines_df)
    assert len(insights) >= 6
    assert any("82.03%" in ins.summary or "Repeat" in ins.title for ins in insights)

    # In-memory export bytes
    csv_bytes = dataframe_to_csv_bytes(prod_perf)
    assert b"product_name" in csv_bytes
    xlsx_bytes = dataframes_to_excel_bytes({"Products": prod_perf.head(10)})
    assert len(xlsx_bytes) > 1000

    # Exported report & chart files from report_generator
    reports_dir = paths.exports_dir / "reports"
    static_dir = paths.exports_dir / "charts" / "static"
    interactive_dir = paths.exports_dir / "charts" / "interactive"
    assert (reports_dir / "executive_summary_report.pdf").stat().st_size > 1000
    assert (reports_dir / "eda_report.xlsx").is_file()
    assert (reports_dir / "sales_analytics_report.xlsx").is_file()
    assert (reports_dir / "product_performance_report.xlsx").is_file()
    assert (reports_dir / "customer_analytics_report.xlsx").is_file()
    assert (reports_dir / "statistical_analysis_report.xlsx").is_file()
    assert (reports_dir / "business_insights_report.md").is_file()
    assert len(list(static_dir.glob("*.png"))) >= 7
    assert len(list(interactive_dir.glob("*.html"))) >= 10
