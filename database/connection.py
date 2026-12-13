"""PostgreSQL connectivity, initialization, and safe query execution via SQLAlchemy.

Security & error handling guarantees:
- Credentials are read strictly from environment variables via `config.settings`.
- Passwords are never logged, printed, or included in raised exception messages.
- Supports read-only connection routing for dashboard queries.
- All parameterized SQL queries use SQLAlchemy `text()` bound parameters.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator, Mapping

import pandas as pd
import psycopg2
from psycopg2 import sql as pg_sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from config.settings import DatabaseConfig, get_database_config, get_paths

logger = logging.getLogger(__name__)


class DatabaseConnectionError(RuntimeError):
    """Sanitized database exception safe to surface to application layers."""


def _sanitize_error_message(exc: Exception, cfg: DatabaseConfig) -> str:
    """Strip any accidental password occurrences from an exception string."""
    raw = str(exc)
    for secret in (cfg.password, cfg.readonly_password):
        if secret:
            raw = raw.replace(secret, "***")
    return raw


_ACTIVE_ENGINES: list[Engine] = []


@lru_cache(maxsize=2)
def get_engine(readonly: bool = False) -> Engine:
    """Create and cache a SQLAlchemy engine for PostgreSQL."""
    cfg = get_database_config()
    if not cfg.is_configured():
        raise DatabaseConnectionError(
            "Database credentials are not configured. Copy `.env.example` to `.env` "
            "and set a valid `DB_PASSWORD`."
        )

    url = cfg.build_sqlalchemy_url(readonly=readonly)
    engine = create_engine(
        url,
        pool_size=cfg.pool_size,
        max_overflow=cfg.max_overflow,
        pool_pre_ping=True,
        connect_args={"connect_timeout": cfg.connect_timeout},
        future=True,
    )
    _ACTIVE_ENGINES.append(engine)
    return engine


def dispose_engines() -> None:
    """Dispose cached SQLAlchemy engines (useful for refresh or test teardown)."""
    while _ACTIVE_ENGINES:
        engine = _ACTIVE_ENGINES.pop()
        engine.dispose()
    get_engine.cache_clear()


@contextmanager
def get_connection(readonly: bool = False) -> Iterator[Connection]:
    """Yield a SQLAlchemy connection with automatic transaction management."""
    cfg = get_database_config()
    try:
        engine = get_engine(readonly=readonly)
        with engine.begin() as conn:
            if readonly:
                conn.execute(text("SET TRANSACTION READ ONLY"))
            yield conn
    except DatabaseConnectionError:
        raise
    except SQLAlchemyError as exc:
        logger.error(
            "Database operation failed on %s: %s",
            cfg.masked_summary(readonly=readonly),
            _sanitize_error_message(exc, cfg),
        )
        raise DatabaseConnectionError(
            "Unable to complete the database operation. Verify PostgreSQL is running "
            "and `.env` settings are correct."
        ) from exc


def check_server_reachable() -> dict[str, Any]:
    """Verify PostgreSQL server accessibility using the `postgres` maintenance DB."""
    cfg = get_database_config()
    if not cfg.is_configured():
        return {
            "reachable": False,
            "database_exists": False,
            "server_version": None,
            "target": cfg.masked_summary(),
            "error": "Database credentials are missing or still set to placeholder values in `.env`.",
        }

    conn = None
    try:
        conn = psycopg2.connect(
            host=cfg.host,
            port=cfg.port,
            dbname="postgres",
            user=cfg.user,
            password=cfg.password,
            connect_timeout=cfg.connect_timeout,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version_str = cur.fetchone()[0]
            cur.execute(
                "SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname = %s);",
                (cfg.database,),
            )
            exists = bool(cur.fetchone()[0])
        return {
            "reachable": True,
            "database_exists": exists,
            "server_version": version_str,
            "target": cfg.masked_summary(),
            "error": None,
        }
    except Exception as exc:
        return {
            "reachable": False,
            "database_exists": False,
            "server_version": None,
            "target": cfg.masked_summary(),
            "error": _sanitize_error_message(exc, cfg),
        }
    finally:
        if conn is not None:
            conn.close()


def create_database_if_not_exists() -> bool:
    """Create `business_sales_db` safely if it does not already exist.

    Returns True if created, False if it already existed.
    Never drops or overwrites any existing database.
    """
    cfg = get_database_config()
    if not cfg.is_configured():
        raise DatabaseConnectionError(
            "Database credentials are not configured in `.env`."
        )

    conn = None
    try:
        conn = psycopg2.connect(
            host=cfg.host,
            port=cfg.port,
            dbname="postgres",
            user=cfg.user,
            password=cfg.password,
            connect_timeout=cfg.connect_timeout,
        )
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname = %s);",
                (cfg.database,),
            )
            exists = bool(cur.fetchone()[0])
            if exists:
                logger.info("Database '%s' already exists.", cfg.database)
                return False

            cur.execute(
                pg_sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(
                    pg_sql.Identifier(cfg.database)
                )
            )
            logger.info("Created PostgreSQL database '%s'.", cfg.database)
            return True
    except Exception as exc:
        raise DatabaseConnectionError(
            f"Failed to verify or create database '{cfg.database}': "
            f"{_sanitize_error_message(exc, cfg)}"
        ) from exc
    finally:
        if conn is not None:
            conn.close()


def execute_sql_file(sql_path: Path) -> None:
    """Execute a SQL script file against the configured target database."""
    if not sql_path.is_file():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")

    sql_content = sql_path.read_text(encoding="utf-8")
    cfg = get_database_config()
    conn = None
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
                cur.execute(sql_content)
        logger.info("Executed SQL script successfully: %s", sql_path.name)
    except Exception as exc:
        raise DatabaseConnectionError(
            f"Failed to execute SQL script '{sql_path.name}': "
            f"{_sanitize_error_message(exc, cfg)}"
        ) from exc
    finally:
        if conn is not None:
            conn.close()


def apply_views() -> None:
    """Apply `database/views.sql` analytical views if present."""
    views_path = get_paths().database_dir / "views.sql"
    if views_path.is_file():
        execute_sql_file(views_path)


def initialize_schema() -> None:
    """Create database (if missing), apply `database/schema.sql`, and create views."""
    create_database_if_not_exists()
    schema_path = get_paths().database_dir / "schema.sql"
    execute_sql_file(schema_path)
    apply_views()


def run_query(
    query: str,
    params: Mapping[str, Any] | None = None,
    readonly: bool = True,
) -> pd.DataFrame:
    """Execute a parameterized SQL query and return the results as a DataFrame."""
    try:
        with get_connection(readonly=readonly) as conn:
            result = conn.execute(text(query), params or {})
            rows = result.fetchall()
            columns = list(result.keys())
            return pd.DataFrame(rows, columns=columns)
    except DatabaseConnectionError:
        raise
    except Exception as exc:
        cfg = get_database_config()
        logger.error("Query execution failed: %s", _sanitize_error_message(exc, cfg))
        raise DatabaseConnectionError(
            "Failed to execute analytical query against PostgreSQL."
        ) from exc


def execute_statement(
    statement: str,
    params: Mapping[str, Any] | None = None,
) -> int:
    """Execute a parameterized DML statement and return affected row count."""
    with get_connection(readonly=False) as conn:
        result = conn.execute(text(statement), params or {})
        return int(result.rowcount or 0)


def test_connection(readonly: bool = True) -> tuple[bool, str]:
    """Quick health-check returning `(is_connected, status_message)` without secrets."""
    cfg = get_database_config()
    try:
        df = run_query("SELECT current_database() AS db, version() AS ver;", readonly=readonly)
        db_name = df.iloc[0]["db"]
        return True, f"Connected to `{db_name}` ({cfg.masked_summary(readonly=readonly)})"
    except DatabaseConnectionError as exc:
        return False, str(exc)


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="PostgreSQL connection & schema utility.")
    parser.add_argument("--check", action="store_true", help="Verify server & database status.")
    parser.add_argument("--init", action="store_true", help="Create database (if missing) and apply schema.sql.")
    args = parser.parse_args()

    if args.init:
        initialize_schema()
        ok, msg = test_connection(readonly=False)
        print(json.dumps({"initialized": ok, "message": msg}, indent=2))
    else:
        print(json.dumps(check_server_reachable(), indent=2))

