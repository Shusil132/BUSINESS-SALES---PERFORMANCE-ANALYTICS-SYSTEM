"""Phase 6 tests for Streamlit 7-page BI application, filters, charts, exports, and error handling."""

from __future__ import annotations

from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from analytics.data_extraction import AnalyticsFilter
from config.settings import get_database_config
from database.connection import check_server_reachable
from utils.filters import sanitize_selection, validate_date_range


def _db_ready() -> bool:
    cfg = get_database_config()
    if not cfg.is_configured():
        return False
    status = check_server_reachable()
    return bool(status["reachable"] and status["database_exists"])


def test_filter_date_range_validation_and_sanitization() -> None:
    """Verify date clamping, inverted range normalization, and allowlist sanitization."""
    min_d = date(2023, 1, 1)
    max_d = date(2026, 11, 30)

    # Inverted range gets swapped cleanly with warning
    s, e, warn = validate_date_range(date(2026, 5, 1), date(2025, 1, 1), min_d, max_d)
    assert s == date(2025, 1, 1)
    assert e == date(2026, 5, 1)
    assert warn is not None

    # Out-of-bounds dates get clamped safely
    s2, e2, warn2 = validate_date_range(date(2020, 1, 1), date(2030, 12, 31), min_d, max_d)
    assert s2 == min_d
    assert e2 == max_d
    assert warn2 is None

    # Allowlist strips unknown / injected strings
    cleaned = sanitize_selection(["South", "INVALID_REGION", "West"], ["North", "South", "East", "West", "Central"])
    assert cleaned == ("South", "West")


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized.",
)
def test_streamlit_app_boots_and_renders_all_7_pages() -> None:
    """Boot app.py via Streamlit AppTest and switch across all 7 pages with zero exceptions."""
    from config.settings import get_paths

    app_file = get_paths().base_dir / "app.py"
    at = AppTest.from_file(str(app_file), default_timeout=45)
    at.run()
    assert not at.exception, f"app.py failed on Executive Overview: {at.exception}"

    page_files = [
        "pages/executive_overview.py",
        "pages/sales_analytics.py",
        "pages/product_analytics.py",
        "pages/customer_analytics.py",
        "pages/regional_analytics.py",
        "pages/order_payment_analytics.py",
        "pages/reports.py",
    ]
    for page_path in page_files:
        at.switch_page(page_path)
        at.run()
        assert not at.exception, f"Exception on page {page_path}: {at.exception}"


@pytest.mark.skipif(
    not _db_ready(),
    reason="PostgreSQL `.env` credentials not configured or `business_sales_db` not initialized.",
)
def test_streamlit_filters_update_kpis_and_reports_exports() -> None:
    """Verify date/region/category filtering updates KPIs, charts, and filtered CSV/Excel/PDF exports."""
    from analytics.kpi_calculations import calculate_executive_kpis
    from analytics.product_analysis import analyze_product_performance, compute_pareto_80_20
    from analytics.regional_analysis import analyze_regional_performance, analyze_top_cities
    from analytics.report_generator import (
        build_executive_pdf_bytes,
        dataframe_to_csv_bytes,
        dataframes_to_excel_bytes,
    )
    from analytics.sales_analysis import (
        analyze_daily_sales,
        analyze_monthly_sales,
        analyze_quarterly_sales,
        analyze_sales_by_category,
    )
    from analytics.insights import generate_dynamic_insights
    from analytics.data_extraction import fetch_order_lines
    from utils.charts import (
        build_city_geo_map_plotly,
        build_daily_sales_plotly,
        build_mom_growth_plotly,
        build_pareto_plotly,
        build_quarterly_sales_plotly,
    )

    full_lines = fetch_order_lines()
    full_kpis = calculate_executive_kpis(full_lines)

    filtered = AnalyticsFilter(
        start_date=date(2025, 1, 1),
        end_date=date(2025, 12, 31),
        regions=("South", "West"),
        categories=("Electronics",),
    )
    sub_lines = fetch_order_lines(filtered)
    sub_kpis = calculate_executive_kpis(sub_lines, filters=filtered)

    assert 0 < sub_kpis.total_revenue < full_kpis.total_revenue
    assert 0 < sub_kpis.completed_orders < full_kpis.completed_orders

    # Chart builders render valid Plotly figures
    assert len(build_daily_sales_plotly(analyze_daily_sales(sub_lines)).data) >= 1
    assert len(build_quarterly_sales_plotly(analyze_quarterly_sales(sub_lines)).data) >= 2
    assert len(build_mom_growth_plotly(analyze_monthly_sales(sub_lines)).data) >= 1
    assert len(build_pareto_plotly(compute_pareto_80_20(analyze_product_performance(sub_lines))).data) >= 2
    assert len(build_city_geo_map_plotly(analyze_top_cities(sub_lines)).data) >= 1

    # Filtered exports reflect filtered counts
    csv_bytes = dataframe_to_csv_bytes(sub_lines)
    assert len(csv_bytes.splitlines()) == len(sub_lines) + 1

    xlsx_bytes = dataframes_to_excel_bytes({"Filtered_Monthly": analyze_monthly_sales(sub_lines)})
    assert len(xlsx_bytes) > 1000

    pdf_bytes = build_executive_pdf_bytes(
        kpis=sub_kpis.to_dict(),
        insights=generate_dynamic_insights(sub_lines, filters=filtered),
        category_df=analyze_sales_by_category(sub_lines),
        regional_df=analyze_regional_performance(sub_lines),
    )
    assert pdf_bytes.startswith(b"%PDF")


def test_streamlit_handles_db_connection_failure_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure DB outages show safe error UI without uncaught exceptions or credential leakage."""
    import streamlit as st
    from config.settings import clear_config_caches, get_paths
    from database.connection import dispose_engines

    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_PORT", "59999")
    monkeypatch.setenv("DB_PASSWORD", "SecretUiPass999!")
    clear_config_caches()
    dispose_engines()
    st.cache_data.clear()

    try:
        app_file = get_paths().base_dir / "app.py"
        at = AppTest.from_file(str(app_file), default_timeout=20)
        at.run()
        assert not at.exception
        error_texts = " ".join(e.value for e in at.error)
        assert "SecretUiPass999!" not in error_texts
    finally:
        clear_config_caches()
        dispose_engines()
        st.cache_data.clear()
