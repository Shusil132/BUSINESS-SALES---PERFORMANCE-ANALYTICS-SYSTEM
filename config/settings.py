"""Centralized application, path, theme, and database configuration.

Loads configuration from environment variables (and `.env` if present) without
hardcoding credentials or exposing sensitive values in logs or UI messages.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

# Load `.env` from project root if available (environment variables still take precedence).
load_dotenv(dotenv_path=ENV_FILE, override=False)


@dataclass(frozen=True)
class PathsConfig:
    """Resolved project directory paths."""

    base_dir: Path = BASE_DIR
    config_dir: Path = BASE_DIR / "config"
    database_dir: Path = BASE_DIR / "database"
    data_dir: Path = BASE_DIR / "data"
    raw_data_dir: Path = BASE_DIR / "data" / "raw"
    dirty_data_dir: Path = BASE_DIR / "data" / "raw" / "dirty_sales_data"
    processed_data_dir: Path = BASE_DIR / "data" / "processed"
    exports_dir: Path = BASE_DIR / "data" / "exports"
    analytics_dir: Path = BASE_DIR / "analytics"
    sql_dir: Path = BASE_DIR / "sql"
    pages_dir: Path = BASE_DIR / "pages"
    utils_dir: Path = BASE_DIR / "utils"
    powerbi_dir: Path = BASE_DIR / "powerbi"
    tests_dir: Path = BASE_DIR / "tests"
    docs_dir: Path = BASE_DIR / "docs"
    screenshots_dir: Path = BASE_DIR / "screenshots"


@dataclass(frozen=True)
class ThemePalette:
    """Design system colour tokens for charts and Streamlit UI."""

    primary: str = "#14213D"       # Navy Blue
    secondary: str = "#2563EB"     # Royal Blue
    background: str = "#F5F7FB"    # Light Grey
    card: str = "#FFFFFF"          # Pure White
    accent: str = "#14B8A6"        # Teal
    positive: str = "#16A34A"      # Green
    negative: str = "#DC2626"      # Red
    warning: str = "#D97706"       # Amber
    text_primary: str = "#0F172A"  # Slate 900
    text_muted: str = "#64748B"    # Slate 500
    border: str = "#E2E8F0"        # Slate 200


@dataclass(frozen=True)
class DatabaseConfig:
    """PostgreSQL connection settings loaded from environment variables."""

    host: str
    port: int
    database: str
    user: str
    password: str
    readonly_user: str
    readonly_password: str
    pool_size: int = 5
    max_overflow: int = 10
    connect_timeout: int = 10

    def build_sqlalchemy_url(self, readonly: bool = False) -> str:
        """Build a SQLAlchemy PostgreSQL+psycopg2 URL with URL-encoded credentials."""
        active_user = (
            self.readonly_user.strip()
            if readonly and self.readonly_user.strip()
            else self.user
        )
        active_password = (
            self.readonly_password
            if readonly and self.readonly_user.strip()
            else self.password
        )
        encoded_user = quote_plus(active_user)
        encoded_password = quote_plus(active_password)
        return (
            f"postgresql+psycopg2://{encoded_user}:{encoded_password}"
            f"@{self.host}:{self.port}/{self.database}"
        )

    def masked_summary(self, readonly: bool = False) -> str:
        """Return a safe connection description with password redacted."""
        active_user = (
            self.readonly_user.strip()
            if readonly and self.readonly_user.strip()
            else self.user
        )
        return (
            f"postgresql+psycopg2://{active_user}:***@"
            f"{self.host}:{self.port}/{self.database}"
        )

    def is_configured(self) -> bool:
        """Check whether required connection fields are present and non-placeholder."""
        placeholder_values = {"", "your_postgres_password_here", "changeme"}
        return (
            bool(self.host.strip())
            and self.port > 0
            and bool(self.database.strip())
            and bool(self.user.strip())
            and self.password.strip() not in placeholder_values
        )


@dataclass(frozen=True)
class AppConfig:
    """General application metadata and analytical business rules."""

    app_env: str
    app_title: str
    log_level: str
    random_seed: int
    recognized_order_statuses: tuple[str, ...] = ("Completed",)
    excluded_revenue_statuses: tuple[str, ...] = ("Cancelled",)
    theme: ThemePalette = ThemePalette()


def _parse_int_env(name: str, default: int) -> int:
    """Safely parse an integer environment variable with validation."""
    raw_value = os.getenv(name, "").strip()
    if not raw_value:
        return default
    try:
        parsed = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"Environment variable '{name}' must be an integer.") from exc
    if parsed <= 0:
        raise ValueError(f"Environment variable '{name}' must be positive.")
    return parsed


@lru_cache(maxsize=1)
def get_paths() -> PathsConfig:
    """Return cached project path configuration."""
    return PathsConfig()


@lru_cache(maxsize=1)
def get_database_config() -> DatabaseConfig:
    """Return cached PostgreSQL configuration loaded from environment variables."""
    return DatabaseConfig(
        host=os.getenv("DB_HOST", "localhost").strip() or "localhost",
        port=_parse_int_env("DB_PORT", 5432),
        database=os.getenv("DB_NAME", "business_sales_db").strip() or "business_sales_db",
        user=os.getenv("DB_USER", "postgres").strip() or "postgres",
        password=os.getenv("DB_PASSWORD", ""),
        readonly_user=os.getenv("DB_READONLY_USER", "").strip(),
        readonly_password=os.getenv("DB_READONLY_PASSWORD", ""),
        pool_size=_parse_int_env("DB_POOL_SIZE", 5),
        max_overflow=_parse_int_env("DB_MAX_OVERFLOW", 10),
        connect_timeout=_parse_int_env("DB_CONNECT_TIMEOUT", 10),
    )


@lru_cache(maxsize=1)
def get_app_config() -> AppConfig:
    """Return cached application configuration."""
    return AppConfig(
        app_env=os.getenv("APP_ENV", "development").strip() or "development",
        app_title=os.getenv(
            "APP_TITLE", "BUSINESS SALES & PERFORMANCE ANALYTICS"
        ).strip(),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
        random_seed=_parse_int_env("RANDOM_SEED", 42),
    )


def clear_config_caches() -> None:
    """Clear cached configuration instances (useful in tests when env changes)."""
    get_paths.cache_clear()
    get_database_config.cache_clear()
    get_app_config.cache_clear()
