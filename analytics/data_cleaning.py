"""Automated data-quality validation, cleaning, and reporting engine.

Design guarantees:
- NEVER modifies or overwrites files inside `data/raw/`.
- Writes cleaned datasets and quality reports strictly to `data/processed/`
  (or a caller-provided output directory).
- Validates schema columns, nulls, duplicates, text domains, date ranges,
  numeric bounds, IQR outliers, and referential integrity across all tables.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config.settings import get_paths

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

VALID_GENDERS = {"Male", "Female", "Non-Binary", "Other"}
VALID_REGIONS = {"North", "South", "East", "West", "Central"}
VALID_ORDER_STATUSES = {"Completed", "Pending", "Processing", "Cancelled"}
VALID_PAYMENT_METHODS = {
    "Credit Card",
    "Debit Card",
    "UPI",
    "Net Banking",
    "PayPal",
    "Cash on Delivery",
}
VALID_PAYMENT_STATUSES = {"Completed", "Pending", "Failed", "Refunded"}

MIN_DIM_DATE = date(2020, 1, 1)
MAX_DIM_DATE = date(2030, 12, 31)

EXPECTED_COLUMNS: dict[str, list[str]] = {
    "customers": [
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
    "products": [
        "product_id",
        "product_name",
        "category",
        "sub_category",
        "unit_price",
        "cost_price",
        "stock_quantity",
        "created_at",
    ],
    "orders": [
        "order_id",
        "customer_id",
        "order_date",
        "order_status",
        "shipping_city",
        "shipping_region",
    ],
    "order_details": [
        "order_detail_id",
        "order_id",
        "product_id",
        "quantity",
        "unit_price",
        "discount",
    ],
    "payments": [
        "payment_id",
        "order_id",
        "payment_date",
        "payment_method",
        "payment_status",
        "amount",
    ],
}


@dataclass
class TableQualityMetrics:
    """Quality audit metrics for a single table."""

    table_name: str
    raw_rows: int
    clean_rows: int
    missing_values_by_column: dict[str, int] = field(default_factory=dict)
    duplicate_rows: int = 0
    duplicate_primary_keys: int = 0
    invalid_dates: int = 0
    invalid_numerics: int = 0
    invalid_domains: int = 0
    orphaned_foreign_keys: int = 0
    outlier_counts: dict[str, int] = field(default_factory=dict)
    issues_found: int = 0

    @property
    def passed_raw_validation(self) -> bool:
        """Return True when the raw table has zero structural/constraint defects."""
        return self.issues_found == 0


def _count_missing_or_blank(series: pd.Series) -> int:
    """Count NaN/None and whitespace-only string values."""
    if pd.api.types.is_string_dtype(series) or series.dtype == object:
        stripped = series.fillna("").astype(str).str.strip()
        return int((series.isna() | (stripped == "")).sum())
    return int(series.isna().sum())


def _detect_iqr_outliers(series: pd.Series) -> int:
    """Count numeric values outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR] (informational)."""
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    if len(numeric) < 4:
        return 0
    q1 = float(numeric.quantile(0.25))
    q3 = float(numeric.quantile(0.75))
    iqr = q3 - q1
    if iqr <= 0:
        return 0
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    return int(((numeric < lower) | (numeric > upper)).sum())


def _normalize_text(series: pd.Series, case_mode: str = "strip") -> pd.Series:
    """Normalize whitespace and optionally apply casing without touching nulls."""
    s = series.where(series.notna(), None)
    cleaned = s.apply(lambda v: str(v).strip() if v is not None else None)
    cleaned = cleaned.replace({"": None, "nan": None, "None": None, "NaN": None})
    if case_mode == "title":
        cleaned = cleaned.apply(
            lambda v: " ".join(v.split()).title() if isinstance(v, str) else v
        )
    elif case_mode == "lower":
        cleaned = cleaned.apply(lambda v: v.lower() if isinstance(v, str) else v)
    elif case_mode == "collapse":
        cleaned = cleaned.apply(lambda v: " ".join(v.split()) if isinstance(v, str) else v)
    return cleaned


def _normalize_payment_method(val: Any) -> Any:
    """Canonicalize payment method casing."""
    if not isinstance(val, str):
        return None
    normalized = " ".join(val.strip().lower().split())
    mapping = {
        "credit card": "Credit Card",
        "debit card": "Debit Card",
        "upi": "UPI",
        "net banking": "Net Banking",
        "paypal": "PayPal",
        "cash on delivery": "Cash on Delivery",
    }
    return mapping.get(normalized, val.strip().title())


def _parse_dates_strict(series: pd.Series) -> pd.Series:
    """Parse dates across ISO and common day-first formats, returning datetime.date or NaT."""
    parsed = pd.to_datetime(series, format="mixed", errors="coerce")
    return parsed.dt.date


def load_dataset_bundle(source_dir: Path, prefix: str = "") -> dict[str, pd.DataFrame]:
    """Read all 5 CSV tables from `source_dir` without modifying source files."""
    tables: dict[str, pd.DataFrame] = {}
    for name in EXPECTED_COLUMNS:
        file_path = source_dir / f"{prefix}{name}.csv"
        if not file_path.is_file():
            raise FileNotFoundError(f"Expected dataset file not found: {file_path}")
        tables[name] = pd.read_csv(file_path)
    return tables


def validate_and_clean_bundle(
    raw_tables: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], dict[str, TableQualityMetrics]]:
    """Audit raw tables for defects and return `(cleaned_tables, quality_metrics)`.

    Input DataFrames are copied so callers' DataFrames are never mutated in-place.
    """
    metrics: dict[str, TableQualityMetrics] = {}

    for name, expected_cols in EXPECTED_COLUMNS.items():
        if name not in raw_tables:
            raise KeyError(f"Missing required table '{name}' in dataset bundle.")
        actual_cols = list(raw_tables[name].columns)
        missing_cols = set(expected_cols) - set(actual_cols)
        if missing_cols:
            raise ValueError(f"Table '{name}' missing columns: {sorted(missing_cols)}")

    # ------------------------------------------------------------------
    # 1. Customers
    # ------------------------------------------------------------------
    cust = raw_tables["customers"].copy()
    c_missing = {col: _count_missing_or_blank(cust[col]) for col in EXPECTED_COLUMNS["customers"]}
    c_dup_rows = int(cust.duplicated().sum())
    c_dup_pk = int(cust["customer_id"].duplicated().sum())

    cust["customer_id"] = pd.to_numeric(cust["customer_id"], errors="coerce")
    cust["customer_name"] = _normalize_text(cust["customer_name"], "title")
    cust["email"] = _normalize_text(cust["email"], "lower")
    cust["phone"] = _normalize_text(cust["phone"], "collapse")
    cust["gender"] = _normalize_text(cust["gender"], "title").replace({"Non-binary": "Non-Binary"})
    cust["city"] = _normalize_text(cust["city"], "title")
    cust["state"] = _normalize_text(cust["state"], "title")
    cust["region"] = _normalize_text(cust["region"], "title")
    reg_dates = _parse_dates_strict(cust["registration_date"])

    valid_email_mask = cust["email"].fillna("").astype(str).str.match(EMAIL_REGEX)
    valid_gender_mask = cust["gender"].isin(VALID_GENDERS)
    valid_region_mask = cust["region"].isin(VALID_REGIONS)
    valid_reg_date_mask = reg_dates.notna() & (reg_dates >= MIN_DIM_DATE) & (reg_dates <= MAX_DIM_DATE)
    valid_cid_mask = cust["customer_id"].notna() & (cust["customer_id"] > 0)

    c_invalid_dates = int((~valid_reg_date_mask).sum())
    c_invalid_domains = int((~valid_email_mask | ~valid_gender_mask | ~valid_region_mask).sum())
    c_invalid_num = int((~valid_cid_mask).sum())

    cust["registration_date"] = reg_dates
    clean_cust = cust[
        valid_cid_mask
        & cust["customer_name"].notna()
        & valid_email_mask
        & cust["phone"].notna()
        & valid_gender_mask
        & cust["city"].notna()
        & cust["state"].notna()
        & valid_region_mask
        & valid_reg_date_mask
    ].copy()
    clean_cust["customer_id"] = clean_cust["customer_id"].astype(int)
    clean_cust = clean_cust.drop_duplicates(subset=["customer_id"]).drop_duplicates(subset=["email"])
    clean_cust["registration_date"] = clean_cust["registration_date"].astype(str)
    clean_cust = clean_cust.reset_index(drop=True)

    c_issues = (
        sum(c_missing.values())
        + c_dup_rows
        + c_dup_pk
        + c_invalid_dates
        + c_invalid_domains
        + c_invalid_num
    )
    metrics["customers"] = TableQualityMetrics(
        table_name="customers",
        raw_rows=len(cust),
        clean_rows=len(clean_cust),
        missing_values_by_column=c_missing,
        duplicate_rows=c_dup_rows,
        duplicate_primary_keys=c_dup_pk,
        invalid_dates=c_invalid_dates,
        invalid_numerics=c_invalid_num,
        invalid_domains=c_invalid_domains,
        issues_found=c_issues,
    )

    # ------------------------------------------------------------------
    # 2. Products
    # ------------------------------------------------------------------
    prod = raw_tables["products"].copy()
    p_missing = {col: _count_missing_or_blank(prod[col]) for col in EXPECTED_COLUMNS["products"]}
    p_dup_rows = int(prod.duplicated().sum())
    p_dup_pk = int(prod["product_id"].duplicated().sum())

    prod["product_id"] = pd.to_numeric(prod["product_id"], errors="coerce")
    prod["product_name"] = _normalize_text(prod["product_name"], "collapse")
    prod["category"] = _normalize_text(prod["category"], "title")
    prod["sub_category"] = _normalize_text(prod["sub_category"], "title")
    prod["unit_price"] = pd.to_numeric(prod["unit_price"], errors="coerce")
    prod["cost_price"] = pd.to_numeric(prod["cost_price"], errors="coerce")
    prod["stock_quantity"] = pd.to_numeric(prod["stock_quantity"], errors="coerce")
    created_ts = pd.to_datetime(prod["created_at"], errors="coerce")

    p_outliers = {
        "unit_price": _detect_iqr_outliers(prod["unit_price"]),
        "cost_price": _detect_iqr_outliers(prod["cost_price"]),
        "stock_quantity": _detect_iqr_outliers(prod["stock_quantity"]),
    }

    valid_pid = prod["product_id"].notna() & (prod["product_id"] > 0)
    valid_up = prod["unit_price"].notna() & (prod["unit_price"] > 0)
    valid_cp = prod["cost_price"].notna() & (prod["cost_price"] >= 0)
    valid_sq = prod["stock_quantity"].notna() & (prod["stock_quantity"] >= 0)
    valid_ts = created_ts.notna()

    p_invalid_num = int((~valid_pid | ~valid_up | ~valid_cp | ~valid_sq).sum())
    p_invalid_dates = int((~valid_ts).sum())

    clean_prod = prod[
        valid_pid
        & prod["product_name"].notna()
        & prod["category"].notna()
        & prod["sub_category"].notna()
        & valid_up
        & valid_cp
        & valid_sq
        & valid_ts
    ].copy()
    clean_prod["product_id"] = clean_prod["product_id"].astype(int)
    clean_prod["stock_quantity"] = clean_prod["stock_quantity"].astype(int)
    clean_prod["unit_price"] = clean_prod["unit_price"].round(2)
    clean_prod["cost_price"] = clean_prod["cost_price"].round(2)
    clean_prod["created_at"] = created_ts.loc[clean_prod.index].dt.strftime("%Y-%m-%d %H:%M:%S")
    clean_prod = clean_prod.drop_duplicates(subset=["product_id"]).reset_index(drop=True)

    p_issues = sum(p_missing.values()) + p_dup_rows + p_dup_pk + p_invalid_num + p_invalid_dates
    metrics["products"] = TableQualityMetrics(
        table_name="products",
        raw_rows=len(prod),
        clean_rows=len(clean_prod),
        missing_values_by_column=p_missing,
        duplicate_rows=p_dup_rows,
        duplicate_primary_keys=p_dup_pk,
        invalid_dates=p_invalid_dates,
        invalid_numerics=p_invalid_num,
        outlier_counts=p_outliers,
        issues_found=p_issues,
    )

    # ------------------------------------------------------------------
    # 3. Orders
    # ------------------------------------------------------------------
    ord_df = raw_tables["orders"].copy()
    o_missing = {col: _count_missing_or_blank(ord_df[col]) for col in EXPECTED_COLUMNS["orders"]}
    o_dup_rows = int(ord_df.duplicated().sum())
    o_dup_pk = int(ord_df["order_id"].duplicated().sum())

    ord_df["order_id"] = pd.to_numeric(ord_df["order_id"], errors="coerce")
    ord_df["customer_id"] = pd.to_numeric(ord_df["customer_id"], errors="coerce")
    order_dates = _parse_dates_strict(ord_df["order_date"])
    ord_df["order_status"] = _normalize_text(ord_df["order_status"], "title")
    ord_df["shipping_city"] = _normalize_text(ord_df["shipping_city"], "title")
    ord_df["shipping_region"] = _normalize_text(ord_df["shipping_region"], "title")

    valid_oid = ord_df["order_id"].notna() & (ord_df["order_id"] > 0)
    valid_cust_fk = ord_df["customer_id"].isin(set(clean_cust["customer_id"]))
    valid_odate = order_dates.notna() & (order_dates >= MIN_DIM_DATE) & (order_dates <= MAX_DIM_DATE)
    valid_ostatus = ord_df["order_status"].isin(VALID_ORDER_STATUSES)
    valid_oregion = ord_df["shipping_region"].isin(VALID_REGIONS)

    o_orphaned = int((~valid_cust_fk).sum())
    o_invalid_dates = int((~valid_odate).sum())
    o_invalid_domains = int((~valid_ostatus | ~valid_oregion).sum())
    o_invalid_num = int((~valid_oid).sum())

    ord_df["order_date"] = order_dates
    clean_ord = ord_df[
        valid_oid
        & valid_cust_fk
        & valid_odate
        & valid_ostatus
        & ord_df["shipping_city"].notna()
        & valid_oregion
    ].copy()
    clean_ord["order_id"] = clean_ord["order_id"].astype(int)
    clean_ord["customer_id"] = clean_ord["customer_id"].astype(int)
    clean_ord["order_date"] = clean_ord["order_date"].astype(str)
    clean_ord = clean_ord.drop_duplicates(subset=["order_id"]).reset_index(drop=True)

    o_issues = (
        sum(o_missing.values())
        + o_dup_rows
        + o_dup_pk
        + o_orphaned
        + o_invalid_dates
        + o_invalid_domains
        + o_invalid_num
    )
    metrics["orders"] = TableQualityMetrics(
        table_name="orders",
        raw_rows=len(ord_df),
        clean_rows=len(clean_ord),
        missing_values_by_column=o_missing,
        duplicate_rows=o_dup_rows,
        duplicate_primary_keys=o_dup_pk,
        invalid_dates=o_invalid_dates,
        invalid_numerics=o_invalid_num,
        invalid_domains=o_invalid_domains,
        orphaned_foreign_keys=o_orphaned,
        issues_found=o_issues,
    )

    # ------------------------------------------------------------------
    # 4. Order Details
    # ------------------------------------------------------------------
    od = raw_tables["order_details"].copy()
    od_missing = {
        col: _count_missing_or_blank(od[col]) for col in EXPECTED_COLUMNS["order_details"]
    }
    od_dup_rows = int(od.duplicated().sum())
    od_dup_pk = int(od["order_detail_id"].duplicated().sum())

    od["order_detail_id"] = pd.to_numeric(od["order_detail_id"], errors="coerce")
    od["order_id"] = pd.to_numeric(od["order_id"], errors="coerce")
    od["product_id"] = pd.to_numeric(od["product_id"], errors="coerce")
    od["quantity"] = pd.to_numeric(od["quantity"], errors="coerce")
    od["unit_price"] = pd.to_numeric(od["unit_price"], errors="coerce")
    od["discount"] = pd.to_numeric(od["discount"], errors="coerce")

    od_outliers = {
        "quantity": _detect_iqr_outliers(od["quantity"]),
        "unit_price": _detect_iqr_outliers(od["unit_price"]),
    }

    valid_od_id = od["order_detail_id"].notna() & (od["order_detail_id"] > 0)
    valid_od_oid = od["order_id"].isin(set(clean_ord["order_id"]))
    valid_od_pid = od["product_id"].isin(set(clean_prod["product_id"]))
    valid_qty = od["quantity"].notna() & (od["quantity"] > 0)
    valid_od_price = od["unit_price"].notna() & (od["unit_price"] > 0)
    valid_disc = od["discount"].notna() & (od["discount"] >= 0) & (od["discount"] < 1)

    od_orphaned = int((~valid_od_oid | ~valid_od_pid).sum())
    od_invalid_num = int((~valid_od_id | ~valid_qty | ~valid_od_price | ~valid_disc).sum())

    clean_od = od[
        valid_od_id
        & valid_od_oid
        & valid_od_pid
        & valid_qty
        & valid_od_price
        & valid_disc
    ].copy()
    for int_col in ("order_detail_id", "order_id", "product_id", "quantity"):
        clean_od[int_col] = clean_od[int_col].astype(int)
    clean_od["unit_price"] = clean_od["unit_price"].round(2)
    clean_od["discount"] = clean_od["discount"].round(4)
    clean_od = clean_od.drop_duplicates(subset=["order_detail_id"]).reset_index(drop=True)

    od_issues = sum(od_missing.values()) + od_dup_rows + od_dup_pk + od_orphaned + od_invalid_num
    metrics["order_details"] = TableQualityMetrics(
        table_name="order_details",
        raw_rows=len(od),
        clean_rows=len(clean_od),
        missing_values_by_column=od_missing,
        duplicate_rows=od_dup_rows,
        duplicate_primary_keys=od_dup_pk,
        invalid_numerics=od_invalid_num,
        orphaned_foreign_keys=od_orphaned,
        outlier_counts=od_outliers,
        issues_found=od_issues,
    )

    # ------------------------------------------------------------------
    # 5. Payments
    # ------------------------------------------------------------------
    pay = raw_tables["payments"].copy()
    pay_missing = {col: _count_missing_or_blank(pay[col]) for col in EXPECTED_COLUMNS["payments"]}
    pay_dup_rows = int(pay.duplicated().sum())
    pay_dup_pk = int(pay["payment_id"].duplicated().sum())

    pay["payment_id"] = pd.to_numeric(pay["payment_id"], errors="coerce")
    pay["order_id"] = pd.to_numeric(pay["order_id"], errors="coerce")
    pay_dates = _parse_dates_strict(pay["payment_date"])
    pay["payment_method"] = pay["payment_method"].apply(_normalize_payment_method)
    pay["payment_status"] = _normalize_text(pay["payment_status"], "title")
    pay["amount"] = pd.to_numeric(pay["amount"], errors="coerce")

    pay_outliers = {"amount": _detect_iqr_outliers(pay["amount"])}

    valid_pay_id = pay["payment_id"].notna() & (pay["payment_id"] > 0)
    valid_pay_oid = pay["order_id"].isin(set(clean_ord["order_id"]))
    valid_pay_date = pay_dates.notna() & (pay_dates >= MIN_DIM_DATE) & (pay_dates <= MAX_DIM_DATE)
    valid_pmethod = pay["payment_method"].isin(VALID_PAYMENT_METHODS)
    valid_pstatus = pay["payment_status"].isin(VALID_PAYMENT_STATUSES)
    valid_pamt = pay["amount"].notna() & (pay["amount"] >= 0)

    pay_orphaned = int((~valid_pay_oid).sum())
    pay_invalid_dates = int((~valid_pay_date).sum())
    pay_invalid_domains = int((~valid_pmethod | ~valid_pstatus).sum())
    pay_invalid_num = int((~valid_pay_id | ~valid_pamt).sum())

    pay["payment_date"] = pay_dates
    clean_pay = pay[
        valid_pay_id
        & valid_pay_oid
        & valid_pay_date
        & valid_pmethod
        & valid_pstatus
        & valid_pamt
    ].copy()
    clean_pay["payment_id"] = clean_pay["payment_id"].astype(int)
    clean_pay["order_id"] = clean_pay["order_id"].astype(int)
    clean_pay["amount"] = clean_pay["amount"].round(2)
    clean_pay["payment_date"] = clean_pay["payment_date"].astype(str)
    clean_pay = clean_pay.drop_duplicates(subset=["payment_id"]).reset_index(drop=True)

    pay_issues = (
        sum(pay_missing.values())
        + pay_dup_rows
        + pay_dup_pk
        + pay_orphaned
        + pay_invalid_dates
        + pay_invalid_domains
        + pay_invalid_num
    )
    metrics["payments"] = TableQualityMetrics(
        table_name="payments",
        raw_rows=len(pay),
        clean_rows=len(clean_pay),
        missing_values_by_column=pay_missing,
        duplicate_rows=pay_dup_rows,
        duplicate_primary_keys=pay_dup_pk,
        invalid_dates=pay_invalid_dates,
        invalid_numerics=pay_invalid_num,
        invalid_domains=pay_invalid_domains,
        orphaned_foreign_keys=pay_orphaned,
        outlier_counts=pay_outliers,
        issues_found=pay_issues,
    )

    cleaned_bundle = {
        "customers": clean_cust,
        "products": clean_prod,
        "orders": clean_ord,
        "order_details": clean_od,
        "payments": clean_pay,
    }
    return cleaned_bundle, metrics


def save_processed_bundle(
    cleaned_tables: dict[str, pd.DataFrame],
    metrics: dict[str, TableQualityMetrics],
    output_dir: Path,
    report_title: str = "Data Quality & Cleaning Report",
) -> dict[str, Path]:
    """Save cleaned CSVs and JSON/Markdown data-quality reports to `output_dir`.

    Safety guard: refuses to write into `data/raw` so raw files are never overwritten.
    """
    raw_dir = get_paths().raw_data_dir.resolve()
    resolved_out = output_dir.resolve()
    if resolved_out == raw_dir or raw_dir in resolved_out.parents:
        raise ValueError("Refusing to write processed outputs inside `data/raw/`.")

    resolved_out.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    for name, df in cleaned_tables.items():
        out_csv = resolved_out / f"{name}.csv"
        df.to_csv(out_csv, index=False)
        written[name] = out_csv

    serializable_metrics = {
        name: {**asdict(m), "passed_raw_validation": m.passed_raw_validation}
        for name, m in metrics.items()
    }
    json_path = resolved_out / "data_quality_report.json"
    json_path.write_text(json.dumps(serializable_metrics, indent=2), encoding="utf-8")
    written["report_json"] = json_path

    md_lines = [
        f"# {report_title}",
        "",
        "| Table | Raw Rows | Clean Rows | Removed | Missing | Duplicates | Invalid Dates | Invalid Numerics | Invalid Domains | Orphaned FKs | Status |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, m in metrics.items():
        missing_total = sum(m.missing_values_by_column.values())
        removed = m.raw_rows - m.clean_rows
        status = "PASS" if m.passed_raw_validation else f"CLEANED ({m.issues_found} defects)"
        md_lines.append(
            f"| `{name}` | {m.raw_rows} | {m.clean_rows} | {removed} | {missing_total} | "
            f"{m.duplicate_rows} | {m.invalid_dates} | {m.invalid_numerics} | "
            f"{m.invalid_domains} | {m.orphaned_foreign_keys} | {status} |"
        )
    md_lines.append("")
    md_lines.append("## IQR Outlier Summary (Informational Only — Valid High-Value Records Retained)")
    for name, m in metrics.items():
        if m.outlier_counts:
            summary_str = ", ".join(f"`{k}`: {v}" for k, v in m.outlier_counts.items())
            md_lines.append(f"- **`{name}`**: {summary_str}")

    md_path = resolved_out / "data_quality_report.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    written["report_md"] = md_path
    return written


def run_quality_pipeline() -> dict[str, Any]:
    """Run validation & cleaning on both `data/raw/` and `data/raw/dirty_sales_data/`."""
    paths = get_paths()

    raw_clean_bundle = load_dataset_bundle(paths.raw_data_dir, prefix="")
    cleaned_primary, clean_metrics = validate_and_clean_bundle(raw_clean_bundle)
    primary_outputs = save_processed_bundle(
        cleaned_primary,
        clean_metrics,
        paths.processed_data_dir / "clean_validated",
        report_title="Primary Raw Dataset Validation Report",
    )

    dirty_bundle = load_dataset_bundle(paths.dirty_data_dir, prefix="dirty_")
    cleaned_dirty, dirty_metrics = validate_and_clean_bundle(dirty_bundle)
    dirty_outputs = save_processed_bundle(
        cleaned_dirty,
        dirty_metrics,
        paths.processed_data_dir / "dirty_cleaned",
        report_title="Dirty Dataset Cleaning & Quality Report",
    )

    return {
        "primary_metrics": {k: asdict(v) for k, v in clean_metrics.items()},
        "dirty_metrics": {k: asdict(v) for k, v in dirty_metrics.items()},
        "primary_outputs": {k: str(v) for k, v in primary_outputs.items()},
        "dirty_outputs": {k: str(v) for k, v in dirty_outputs.items()},
    }


if __name__ == "__main__":
    print(json.dumps(run_quality_pipeline(), indent=2))
