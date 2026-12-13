"""Phase 1 unit tests for configuration, paths, security masking, and directory structure."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from config.settings import (
    DatabaseConfig,
    ThemePalette,
    clear_config_caches,
    get_app_config,
    get_database_config,
    get_paths,
)


def test_project_directories_exist() -> None:
    """Verify all required modular project directories exist."""
    paths = get_paths()
    expected_dirs = [
        paths.config_dir,
        paths.database_dir,
        paths.raw_data_dir,
        paths.dirty_data_dir,
        paths.processed_data_dir,
        paths.exports_dir,
        paths.analytics_dir,
        paths.sql_dir,
        paths.pages_dir,
        paths.utils_dir,
        paths.powerbi_dir,
        paths.tests_dir,
        paths.docs_dir,
        paths.screenshots_dir,
    ]
    for directory in expected_dirs:
        assert directory.is_dir(), f"Missing expected directory: {directory}"


def test_env_example_and_gitignore_exist() -> None:
    """Ensure credential template and gitignore protections exist."""
    paths = get_paths()
    env_example = paths.base_dir / ".env.example"
    gitignore = paths.base_dir / ".gitignore"

    assert env_example.is_file()
    assert gitignore.is_file()

    env_text = env_example.read_text(encoding="utf-8")
    for key in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        assert key in env_text

    gitignore_text = gitignore.read_text(encoding="utf-8")
    assert ".env" in gitignore_text


def test_database_config_masks_password_and_encodes_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure passwords are never exposed in summaries and special chars are URL-encoded."""
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_PORT", "5432")
    monkeypatch.setenv("DB_NAME", "business_sales_db")
    monkeypatch.setenv("DB_USER", "analytics_admin")
    monkeypatch.setenv("DB_PASSWORD", "p@ss:w0rd!")
    monkeypatch.setenv("DB_READONLY_USER", "bi_reader")
    monkeypatch.setenv("DB_READONLY_PASSWORD", "r3@d_only")
    clear_config_caches()

    db_cfg = get_database_config()
    assert db_cfg.is_configured() is True

    masked = db_cfg.masked_summary()
    assert "p@ss:w0rd!" not in masked
    assert "***" in masked

    url = db_cfg.build_sqlalchemy_url(readonly=False)
    assert "p%40ss%3Aw0rd%21" in url

    ro_url = db_cfg.build_sqlalchemy_url(readonly=True)
    assert "bi_reader" in ro_url
    assert "r3%40d_only" in ro_url

    clear_config_caches()


def test_placeholder_password_detected_as_unconfigured() -> None:
    """Placeholder passwords must not pass configuration readiness checks."""
    cfg = DatabaseConfig(
        host="localhost",
        port=5432,
        database="business_sales_db",
        user="postgres",
        password="your_postgres_password_here",
        readonly_user="",
        readonly_password="",
    )
    assert cfg.is_configured() is False


def test_invalid_port_raises_value_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Non-numeric or non-positive ports should raise clear ValueErrors."""
    monkeypatch.setenv("DB_PORT", "not_a_number")
    clear_config_caches()
    with pytest.raises(ValueError, match="DB_PORT"):
        get_database_config()
    clear_config_caches()


def test_theme_palette_and_app_config() -> None:
    """Verify design tokens and app business rules match specification."""
    app_cfg = get_app_config()
    assert app_cfg.theme == ThemePalette()
    assert app_cfg.theme.primary == "#14213D"
    assert app_cfg.theme.secondary == "#2563EB"
    assert app_cfg.theme.background == "#F5F7FB"
    assert app_cfg.theme.card == "#FFFFFF"
    assert app_cfg.theme.accent == "#14B8A6"
    assert "Cancelled" in app_cfg.excluded_revenue_statuses


@pytest.mark.parametrize(
    "module_name",
    [
        "streamlit",
        "pandas",
        "numpy",
        "scipy",
        "plotly",
        "matplotlib",
        "seaborn",
        "sqlalchemy",
        "psycopg2",
        "dotenv",
        "fpdf",
        "openpyxl",
    ],
)
def test_required_dependencies_importable(module_name: str) -> None:
    """Confirm all required third-party dependencies import cleanly on Python 3.13.2."""
    mod = importlib.import_module(module_name)
    assert mod is not None
