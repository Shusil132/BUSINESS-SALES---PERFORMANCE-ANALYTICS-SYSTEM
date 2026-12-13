"""Page 7: Reports & Downloads — Dynamic filtered CSV, Excel, PDF, insights, and chart exports."""

from __future__ import annotations

import streamlit as st

from analytics.customer_analysis import (
    analyze_customer_lifetime,
    analyze_customer_retention_cohorts,
    compute_rfm_segmentation,
)
from analytics.insights import generate_dynamic_insights
from analytics.kpi_calculations import calculate_executive_kpis
from analytics.product_analysis import analyze_product_performance, analyze_subcategory_profitability
from analytics.regional_analysis import analyze_regional_performance
from analytics.report_generator import (
    build_executive_pdf_bytes,
    dataframe_to_csv_bytes,
    dataframes_to_excel_bytes,
)
from analytics.sales_analysis import (
    analyze_monthly_sales,
    analyze_quarterly_sales,
    analyze_sales_by_category,
    analyze_yearly_sales,
)
from analytics.statistical_analysis import run_full_statistical_suite
from config.settings import get_paths
from utils.filters import get_active_filter
from utils.helpers import (
    cached_raw_table,
    format_currency,
    load_safe_dashboard_data,
    render_kpi_card,
    render_page_header,
)


def render() -> None:
    """Render the Reports & Downloads page reflecting all active filters."""
    render_page_header(
        "Reports & Downloads",
        "Export filtered datasets, summary workbooks (CSV/Excel), executive PDF reports, insights, and charts.",
    )

    filters = get_active_filter()
    loaded = load_safe_dashboard_data(filters)
    if loaded is None:
        return
    lines_df, orders_df = loaded

    if lines_df.empty:
        st.info("No records match the active filters to export.")
        return

    products_df = cached_raw_table("products")
    customers_df = cached_raw_table("customers")

    kpis = calculate_executive_kpis(
        lines_df,
        filters=filters,
        total_customers_override=len(customers_df),
        total_products_override=len(products_df),
    )
    monthly_df = analyze_monthly_sales(lines_df)
    quarterly_df = analyze_quarterly_sales(lines_df)
    yearly_df = analyze_yearly_sales(lines_df)
    category_df = analyze_sales_by_category(lines_df)
    regional_df = analyze_regional_performance(lines_df)
    prod_df = analyze_product_performance(lines_df, products_df)
    subcat_df = analyze_subcategory_profitability(lines_df)
    clv_df = analyze_customer_lifetime(lines_df, customers_df)
    rfm_customers, rfm_summary = compute_rfm_segmentation(lines_df)
    cohort_df = analyze_customer_retention_cohorts(lines_df)
    stats_res = run_full_statistical_suite(lines_df)
    insights = generate_dynamic_insights(lines_df, filters=filters)

    st.info(
        f"Active Filter Scope: **{filters.start_date} to {filters.end_date}** | "
        f"Regions: **{', '.join(filters.regions) if filters.regions else 'All'}** | "
        f"Categories: **{', '.join(filters.categories) if filters.categories else 'All'}** | "
        f"Statuses: **{', '.join(filters.order_statuses) if filters.order_statuses else 'All'}**"
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Filtered Rows", f"{len(lines_df):,}", f"Orders: {len(orders_df):,}")
    with c2:
        render_kpi_card("Filtered Revenue", format_currency(kpis.total_revenue))
    with c3:
        render_kpi_card("Filtered Profit", format_currency(kpis.total_profit))
    with c4:
        render_kpi_card("Generated Insights", f"{len(insights)}", "Live from PostgreSQL")

    st.subheader("1. Executive PDF & Filtered CSV / Excel Reports")
    col_a, col_b, col_c = st.columns(3)

    with col_a:
        st.markdown("**Executive & Sales Reports**")
        pdf_bytes = build_executive_pdf_bytes(
            kpis=kpis.to_dict(),
            insights=insights,
            category_df=category_df,
            regional_df=regional_df,
        )
        st.download_button(
            "Download Executive Summary (PDF)",
            data=pdf_bytes,
            file_name="executive_summary_report.pdf",
            mime="application/pdf",
            width="stretch",
        )
        st.download_button(
            "Download Filtered Sales Lines (CSV)",
            data=dataframe_to_csv_bytes(lines_df),
            file_name="filtered_sales_lines.csv",
            mime="text/csv",
            width="stretch",
        )
        sales_xlsx = dataframes_to_excel_bytes(
            {
                "Monthly_Sales": monthly_df,
                "Quarterly_Sales": quarterly_df,
                "Yearly_Sales": yearly_df,
                "Category_Sales": category_df,
                "Regional_Sales": regional_df,
            }
        )
        st.download_button(
            "Download Sales Summary Workbook (Excel)",
            data=sales_xlsx,
            file_name="filtered_sales_summary.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

    with col_b:
        st.markdown("**Product & Customer Reports**")
        st.download_button(
            "Download Product Performance (CSV)",
            data=dataframe_to_csv_bytes(prod_df),
            file_name="filtered_product_performance.csv",
            mime="text/csv",
            width="stretch",
        )
        prod_xlsx = dataframes_to_excel_bytes(
            {"SKU_Performance": prod_df, "Subcategory_Profit": subcat_df}
        )
        st.download_button(
            "Download Product Workbook (Excel)",
            data=prod_xlsx,
            file_name="filtered_product_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        st.download_button(
            "Download Customer & CLV Report (CSV)",
            data=dataframe_to_csv_bytes(clv_df),
            file_name="filtered_customer_analysis.csv",
            mime="text/csv",
            width="stretch",
        )
        cust_xlsx = dataframes_to_excel_bytes(
            {
                "Customer_CLV": clv_df,
                "RFM_Summary": rfm_summary,
                "RFM_Customers": rfm_customers,
                "Retention_Cohorts": cohort_df,
            }
        )
        st.download_button(
            "Download Customer & RFM Workbook (Excel)",
            data=cust_xlsx,
            file_name="filtered_customer_rfm_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

    with col_c:
        st.markdown("**Statistics & Dynamic Insights**")
        import pandas as pd

        insights_df = pd.DataFrame([i.to_dict() for i in insights])
        st.download_button(
            "Download Business Insights (CSV)",
            data=dataframe_to_csv_bytes(insights_df),
            file_name="dynamic_business_insights.csv",
            mime="text/csv",
            width="stretch",
        )
        stats_xlsx = dataframes_to_excel_bytes(
            {
                "Descriptive_Stats": stats_res["descriptive_statistics"],
                "Correlation_Matrix": stats_res["correlation_matrix"].reset_index(),
                "Hypothesis_Tests": pd.DataFrame(stats_res["hypothesis_tests"]),
            }
        )
        st.download_button(
            "Download Statistical Analysis (Excel)",
            data=stats_xlsx,
            file_name="filtered_statistical_analysis.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

    st.subheader("2. Statistical Summary & Exported Chart Artifacts")
    tab_stat, tab_charts = st.tabs(["Statistical & Hypothesis Summary", "Analytical Chart Downloads"])
    with tab_stat:
        st.dataframe(stats_res["descriptive_statistics"], width="stretch", hide_index=True)
        for test_item in stats_res["hypothesis_tests"]:
            st.markdown(f"**{test_item['test_name']}**: {test_item['business_interpretation']}")

    with tab_charts:
        paths = get_paths()
        static_charts = sorted((paths.exports_dir / "charts" / "static").glob("*.png"))
        interactive_charts = sorted((paths.exports_dir / "charts" / "interactive").glob("*.html"))
        ch1, ch2 = st.columns(2)
        with ch1:
            st.markdown("**Static Charts (PNG)**")
            for png_path in static_charts:
                st.download_button(
                    f"Download {png_path.name}",
                    data=png_path.read_bytes(),
                    file_name=png_path.name,
                    mime="image/png",
                    key=f"dl_png_{png_path.name}",
                )
        with ch2:
            st.markdown("**Interactive Charts (HTML)**")
            for html_path in interactive_charts:
                st.download_button(
                    f"Download {html_path.name}",
                    data=html_path.read_bytes(),
                    file_name=html_path.name,
                    mime="text/html",
                    key=f"dl_html_{html_path.name}",
                )


render()
