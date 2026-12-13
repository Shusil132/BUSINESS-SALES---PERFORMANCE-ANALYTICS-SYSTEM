"""Analytical report generator exporting CSV, Excel (.xlsx), JSON, Markdown, and PDF reports."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos

from analytics.customer_analysis import (
    analyze_customer_lifetime,
    analyze_customer_retention_cohorts,
    analyze_retention_and_cadence,
    compute_rfm_segmentation,
)
from analytics.data_extraction import AnalyticsFilter, fetch_order_lines, fetch_raw_table
from analytics.eda import run_exploratory_data_analysis
from analytics.insights import BusinessInsight, generate_dynamic_insights
from analytics.kpi_calculations import calculate_executive_kpis
from analytics.product_analysis import (
    analyze_product_performance,
    analyze_subcategory_profitability,
    detect_declining_products,
)
from analytics.regional_analysis import analyze_regional_performance, analyze_top_cities
from analytics.sales_analysis import (
    analyze_monthly_sales,
    analyze_quarterly_sales,
    analyze_sales_by_category,
    analyze_yearly_sales,
)
from analytics.statistical_analysis import run_full_statistical_suite
from config.settings import get_paths


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame cleanly as UTF-8 CSV bytes for downloads."""
    return df.to_csv(index=False).encode("utf-8")


def dataframes_to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Write multiple DataFrames into an in-memory multi-sheet `.xlsx` workbook."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_name = sheet_name[:31]
            df.to_excel(writer, sheet_name=safe_name, index=False)
    buffer.seek(0)
    return buffer.getvalue()


def _sanitize_pdf_text(value: str) -> str:
    """Normalize Unicode punctuation to Latin-1 safe characters for standard PDF fonts."""
    return (
        value.replace("—", "-")
        .replace("–", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
        .encode("latin-1", errors="replace")
        .decode("latin-1")
    )


def build_executive_pdf_bytes(
    kpis: dict[str, Any],
    insights: list[BusinessInsight],
    category_df: pd.DataFrame,
    regional_df: pd.DataFrame,
    title: str = "Business Sales & Performance Analytics - Executive Report",
) -> bytes:
    """Generate a clean executive summary PDF report in memory."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header bar
    pdf.set_fill_color(20, 33, 61)
    pdf.rect(0, 0, 210, 24, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_xy(12, 8)
    pdf.cell(pdf.epw, 8, _sanitize_pdf_text(title))

    pdf.set_text_color(15, 23, 42)
    pdf.set_xy(pdf.l_margin, 30)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(pdf.epw, 8, "1. Executive KPI Scorecard", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)

    kpi_rows = [
        ("Total Realized Revenue", f"${kpis.get('total_revenue', 0):,.2f}"),
        ("Total Realized Profit", f"${kpis.get('total_profit', 0):,.2f}"),
        ("Profit Margin", f"{kpis.get('profit_margin_pct', 0):.2f}%"),
        ("Total Orders / Completed Orders", f"{kpis.get('total_orders', 0):,} / {kpis.get('completed_orders', 0):,}"),
        ("Average Order Value (AOV)", f"${kpis.get('average_order_value', 0):,.2f}"),
        ("Active Customers / Repeat Rate", f"{kpis.get('active_buying_customers', 0):,} / {kpis.get('repeat_purchase_rate_pct', 0):.2f}%"),
        ("Order Cancellation Rate", f"{kpis.get('cancellation_rate_pct', 0):.2f}%"),
    ]
    for label, val in kpi_rows:
        pdf.cell(95, 6, _sanitize_pdf_text(label), border=1)
        pdf.cell(90, 6, _sanitize_pdf_text(val), border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(pdf.epw, 8, "2. Category Performance Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(60, 6, "Category", border=1)
    pdf.cell(42, 6, "Revenue", border=1)
    pdf.cell(42, 6, "Profit", border=1)
    pdf.cell(41, 6, "Margin %", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    for _, row in category_df.head(8).iterrows():
        pdf.cell(60, 6, _sanitize_pdf_text(str(row["category"])), border=1)
        pdf.cell(42, 6, f"${float(row['realized_revenue']):,.2f}", border=1)
        pdf.cell(42, 6, f"${float(row['realized_profit']):,.2f}", border=1)
        pdf.cell(41, 6, f"{float(row['profit_margin_pct']):.2f}%", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(pdf.epw, 8, "3. Regional Performance Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(48, 6, "Region", border=1)
    pdf.cell(45, 6, "Revenue", border=1)
    pdf.cell(45, 6, "Profit", border=1)
    pdf.cell(47, 6, "Share %", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    for _, row in regional_df.iterrows():
        pdf.cell(48, 6, _sanitize_pdf_text(str(row["region"])), border=1)
        pdf.cell(45, 6, f"${float(row['realized_revenue']):,.2f}", border=1)
        pdf.cell(45, 6, f"${float(row['realized_profit']):,.2f}", border=1)
        pdf.cell(47, 6, f"{float(row['revenue_share_pct']):.2f}%", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(pdf.epw, 8, "4. Dynamic Business Insights", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    for item in insights:
        pdf.set_font("Helvetica", "B", 9)
        pdf.multi_cell(pdf.epw, 5, _sanitize_pdf_text(f"[{item.category}] {item.title}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(pdf.epw, 5, _sanitize_pdf_text(f"  {item.summary}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.multi_cell(pdf.epw, 5, _sanitize_pdf_text(f"  Action: {item.recommendation}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)

    return bytes(pdf.output())


def generate_all_analytical_reports(
    filters: AnalyticsFilter | None = None,
) -> dict[str, Path]:
    """Generate and export all 6 analytical reports (CSV, Excel, JSON/MD, PDF) to `data/exports/reports/`."""
    out_dir = get_paths().exports_dir / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)

    lines_df = fetch_order_lines(filters)
    products_df = fetch_raw_table("products")
    customers_df = fetch_raw_table("customers")

    kpis = calculate_executive_kpis(lines_df, filters=filters)
    eda_res = run_exploratory_data_analysis(lines_df)
    monthly_df = analyze_monthly_sales(lines_df)
    quarterly_df = analyze_quarterly_sales(lines_df)
    yearly_df = analyze_yearly_sales(lines_df)
    category_df = analyze_sales_by_category(lines_df)
    regional_df = analyze_regional_performance(lines_df)
    cities_df = analyze_top_cities(lines_df, top_n=20)
    product_perf_df = analyze_product_performance(lines_df, products_df)
    subcat_df = analyze_subcategory_profitability(lines_df)
    declining_df = detect_declining_products(lines_df)
    cust_clv_df = analyze_customer_lifetime(lines_df, customers_df)
    rfm_cust_df, rfm_summary_df = compute_rfm_segmentation(lines_df)
    cohort_df = analyze_customer_retention_cohorts(lines_df)
    retention_summary = analyze_retention_and_cadence(lines_df, total_registered_customers=len(customers_df))
    stats_res = run_full_statistical_suite(lines_df)
    insights = generate_dynamic_insights(lines_df, filters=filters)

    written: dict[str, Path] = {}

    # 1. EDA Report (JSON + Excel)
    eda_summary_payload = {
        "date_span": eda_res["date_span"],
        "table_profiles": eda_res["table_profiles"],
        "categorical_summaries": eda_res["categorical_summaries"],
    }
    eda_json = out_dir / "eda_report.json"
    eda_json.write_text(json.dumps(eda_summary_payload, indent=2), encoding="utf-8")
    written["eda_json"] = eda_json

    eda_xlsx = out_dir / "eda_report.xlsx"
    eda_xlsx.write_bytes(
        dataframes_to_excel_bytes(
            {
                "Table_Profiles": pd.DataFrame(eda_res["table_profiles"]),
                "Numeric_Distributions": eda_res["numeric_distributions"],
                "Correlation_Matrix": eda_res["correlation_matrix"].reset_index(),
            }
        )
    )
    written["eda_excel"] = eda_xlsx

    # 2. Sales Analytics Report (CSV + Excel)
    sales_csv = out_dir / "sales_analytics_monthly.csv"
    monthly_df.to_csv(sales_csv, index=False)
    written["sales_csv"] = sales_csv

    sales_xlsx = out_dir / "sales_analytics_report.xlsx"
    sales_xlsx.write_bytes(
        dataframes_to_excel_bytes(
            {
                "Executive_KPIs": pd.DataFrame([kpis.to_dict()]),
                "Monthly_Sales": monthly_df,
                "Quarterly_Sales": quarterly_df,
                "Yearly_Sales": yearly_df,
                "Category_Sales": category_df,
                "Regional_Sales": regional_df,
                "Top_Cities": cities_df,
            }
        )
    )
    written["sales_excel"] = sales_xlsx

    # 3. Product Performance Report (CSV + Excel)
    prod_csv = out_dir / "product_performance_report.csv"
    product_perf_df.to_csv(prod_csv, index=False)
    written["product_csv"] = prod_csv

    prod_xlsx = out_dir / "product_performance_report.xlsx"
    prod_xlsx.write_bytes(
        dataframes_to_excel_bytes(
            {
                "SKU_Performance": product_perf_df,
                "Subcategory_Profit": subcat_df,
                "Declining_Products": declining_df,
            }
        )
    )
    written["product_excel"] = prod_xlsx

    # 4. Customer Analytics Report (CSV + Excel)
    cust_csv = out_dir / "customer_analytics_report.csv"
    cust_clv_df.to_csv(cust_csv, index=False)
    written["customer_csv"] = cust_csv

    cust_xlsx = out_dir / "customer_analytics_report.xlsx"
    cust_xlsx.write_bytes(
        dataframes_to_excel_bytes(
            {
                "Customer_Lifetime": cust_clv_df,
                "RFM_Segments": rfm_summary_df,
                "RFM_Customers": rfm_cust_df,
                "Retention_Cohorts": cohort_df,
                "Retention_KPIs": pd.DataFrame([retention_summary]),
            }
        )
    )
    written["customer_excel"] = cust_xlsx

    # 5. Statistical Analysis Report (CSV + Excel)
    stats_csv = out_dir / "statistical_descriptive_report.csv"
    stats_res["descriptive_statistics"].to_csv(stats_csv, index=False)
    written["statistical_csv"] = stats_csv

    stats_xlsx = out_dir / "statistical_analysis_report.xlsx"
    stats_xlsx.write_bytes(
        dataframes_to_excel_bytes(
            {
                "Descriptive_Stats": stats_res["descriptive_statistics"],
                "Correlations": stats_res["correlation_matrix"].reset_index(),
                "Hypothesis_Tests": pd.DataFrame(stats_res["hypothesis_tests"]),
            }
        )
    )
    written["statistical_excel"] = stats_xlsx

    # 6. Business Insights Report (JSON + Markdown + Executive PDF)
    insights_df = pd.DataFrame([ins.to_dict() for ins in insights])
    insights_csv = out_dir / "business_insights_report.csv"
    insights_df.to_csv(insights_csv, index=False)
    written["insights_csv"] = insights_csv

    insights_md = out_dir / "business_insights_report.md"
    md_lines = ["# Dynamic Business Insights Report", ""]
    for ins in insights:
        md_lines.extend(
            [
                f"## [{ins.category}] {ins.title}",
                f"- **Finding**: {ins.summary}",
                f"- **Recommendation**: {ins.recommendation}",
                "",
            ]
        )
    insights_md.write_text("\n".join(md_lines), encoding="utf-8")
    written["insights_md"] = insights_md

    exec_pdf = out_dir / "executive_summary_report.pdf"
    exec_pdf.write_bytes(
        build_executive_pdf_bytes(
            kpis=kpis.to_dict(),
            insights=insights,
            category_df=category_df,
            regional_df=regional_df,
        )
    )
    written["executive_pdf"] = exec_pdf

    return written


if __name__ == "__main__":
    from analytics.visualizations import generate_all_charts

    reports = generate_all_analytical_reports()
    charts = generate_all_charts()
    print(
        json.dumps(
            {
                "reports": {k: str(v) for k, v in reports.items()},
                "static_charts": [str(p) for p in charts["static"]],
                "interactive_charts": [str(p) for p in charts["interactive"]],
            },
            indent=2,
        )
    )
