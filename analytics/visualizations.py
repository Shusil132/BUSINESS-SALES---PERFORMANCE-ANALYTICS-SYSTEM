"""Visualization generator for static Matplotlib/Seaborn PNGs and interactive Plotly HTMLs.

Maintains a consistent business intelligence visual identity:
- Primary:   Navy Blue (#14213D)
- Secondary: Royal Blue (#2563EB)
- Accent:    Teal (#14B8A6)
- Positive:  Green (#16A34A)
- Negative:  Red (#DC2626)
- Background / Card: #F5F7FB / #FFFFFF
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns

from analytics.customer_analysis import (
    analyze_customer_retention_cohorts,
    compute_rfm_segmentation,
)
from analytics.data_extraction import (
    fetch_order_lines,
    fetch_orders_summary,
    fetch_raw_table,
)
from analytics.order_payment_analysis import (
    analyze_order_statuses,
    analyze_payment_methods,
)
from analytics.product_analysis import (
    analyze_product_performance,
    get_top_and_bottom_products,
)
from analytics.regional_analysis import analyze_regional_performance
from analytics.sales_analysis import (
    analyze_monthly_sales,
    analyze_sales_by_category,
    analyze_yearly_sales,
)
from analytics.statistical_analysis import compute_correlation_matrix
from config.settings import ThemePalette, get_paths

PALETTE = ThemePalette()

sns.set_theme(
    style="whitegrid",
    rc={
        "axes.facecolor": PALETTE.card,
        "figure.facecolor": PALETTE.card,
        "axes.edgecolor": PALETTE.border,
        "grid.color": "#E2E8F0",
        "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    },
)


def apply_plotly_theme(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    """Apply consistent BI dashboard typography, spacing, and colour styling to Plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color=PALETTE.primary, family="Segoe UI, Arial, sans-serif")),
        height=height,
        margin=dict(l=24, r=24, t=48, b=24),
        paper_bgcolor=PALETTE.card,
        plot_bgcolor=PALETTE.card,
        font=dict(color=PALETTE.text_primary, family="Segoe UI, Arial, sans-serif", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        hoverlabel=dict(bgcolor=PALETTE.primary, font_color="#FFFFFF"),
    )
    fig.update_xaxes(showgrid=False, linecolor=PALETTE.border)
    fig.update_yaxes(gridcolor="#EEF2F7", zerolinecolor=PALETTE.border)
    return fig


# ------------------------------------------------------------------------------
# Reusable Interactive Plotly Figure Builders (Shared with Streamlit Dashboard)
# ------------------------------------------------------------------------------
def build_monthly_revenue_plotly(monthly_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["realized_revenue"],
            name="Monthly Revenue",
            mode="lines+markers",
            line=dict(color=PALETTE.secondary, width=2.5),
            marker=dict(size=5),
        )
    )
    if "rolling_3m_avg_revenue" in monthly_df.columns:
        fig.add_trace(
            go.Scatter(
                x=monthly_df["year_month"],
                y=monthly_df["rolling_3m_avg_revenue"],
                name="3-Month Rolling Avg",
                mode="lines",
                line=dict(color=PALETTE.accent, width=2, dash="dash"),
            )
        )
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "Monthly Realized Revenue Trend")


def build_yearly_revenue_profit_plotly(yearly_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=yearly_df["year"].astype(str),
            y=yearly_df["realized_revenue"],
            name="Revenue",
            marker_color=PALETTE.primary,
        )
    )
    fig.add_trace(
        go.Bar(
            x=yearly_df["year"].astype(str),
            y=yearly_df["realized_profit"],
            name="Profit",
            marker_color=PALETTE.accent,
        )
    )
    fig.update_layout(barmode="group")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "Annual Revenue vs Profit")


def build_category_performance_plotly(cat_df: pd.DataFrame) -> go.Figure:
    sorted_df = cat_df.sort_values("realized_revenue", ascending=True)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=sorted_df["category"],
            x=sorted_df["realized_revenue"],
            name="Revenue",
            orientation="h",
            marker_color=PALETTE.secondary,
        )
    )
    fig.add_trace(
        go.Bar(
            y=sorted_df["category"],
            x=sorted_df["realized_profit"],
            name="Profit",
            orientation="h",
            marker_color=PALETTE.accent,
        )
    )
    fig.update_layout(barmode="group")
    fig.update_xaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "Sales & Profit by Category")


def build_regional_performance_plotly(regional_df: pd.DataFrame) -> go.Figure:
    sorted_df = regional_df.sort_values("realized_revenue", ascending=False)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=sorted_df["region"],
            y=sorted_df["realized_revenue"],
            name="Revenue",
            marker_color=PALETTE.primary,
        )
    )
    fig.add_trace(
        go.Bar(
            x=sorted_df["region"],
            y=sorted_df["realized_profit"],
            name="Profit",
            marker_color=PALETTE.accent,
        )
    )
    fig.update_layout(barmode="group")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "Revenue & Profit by Region")


def build_top_products_plotly(top_df: pd.DataFrame, title: str = "Top 10 Products by Revenue") -> go.Figure:
    sorted_df = top_df.sort_values("realized_revenue", ascending=True)
    fig = px.bar(
        sorted_df,
        x="realized_revenue",
        y="product_name",
        orientation="h",
        color="profit_margin_pct",
        color_continuous_scale=["#93C5FD", PALETTE.secondary, PALETTE.primary],
        labels={"realized_revenue": "Revenue ($)", "product_name": "Product", "profit_margin_pct": "Margin %"},
    )
    fig.update_xaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, title)


def build_order_status_plotly(status_df: pd.DataFrame) -> go.Figure:
    color_map = {
        "Completed": PALETTE.positive,
        "Processing": PALETTE.secondary,
        "Pending": PALETTE.warning,
        "Cancelled": PALETTE.negative,
    }
    colors = [color_map.get(s, PALETTE.primary) for s in status_df["order_status"]]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=status_df["order_status"],
                values=status_df["order_count"],
                hole=0.52,
                marker=dict(colors=colors),
                textinfo="label+percent",
            )
        ]
    )
    return apply_plotly_theme(fig, "Order Status Distribution")


def build_payment_method_plotly(payment_df: pd.DataFrame) -> go.Figure:
    sorted_df = payment_df.sort_values("total_attempts", ascending=True)
    fig = px.bar(
        sorted_df,
        x="total_attempts",
        y="payment_method",
        orientation="h",
        text="attempt_share_pct",
        color_discrete_sequence=[PALETTE.accent],
        labels={"total_attempts": "Transactions", "payment_method": "Payment Method"},
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    return apply_plotly_theme(fig, "Payment Method Distribution")


def build_rfm_segmentation_plotly(rfm_summary_df: pd.DataFrame) -> go.Figure:
    sorted_df = rfm_summary_df.sort_values("total_segment_revenue", ascending=False)
    fig = px.bar(
        sorted_df,
        x="rfm_segment",
        y="total_segment_revenue",
        color="customer_count",
        text="customer_count",
        color_continuous_scale=[PALETTE.accent, PALETTE.secondary, PALETTE.primary],
        labels={
            "rfm_segment": "RFM Segment",
            "total_segment_revenue": "Segment Revenue ($)",
            "customer_count": "Customers",
        },
    )
    fig.update_traces(texttemplate="%{text} buyers", textposition="outside")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "RFM Customer Segmentation Revenue & Size")


def build_cohort_retention_plotly(cohort_df: pd.DataFrame) -> go.Figure:
    pivot = cohort_df.pivot(index="cohort_year", columns="year_offset", values="retention_rate_pct").fillna(0)
    fig = px.imshow(
        pivot,
        text_auto=".1f",
        color_continuous_scale="Blues",
        labels=dict(x="Years Since First Purchase", y="Cohort Year", color="Retention %"),
    )
    return apply_plotly_theme(fig, "Annual Cohort Retention Matrix (%)")


def build_correlation_plotly(corr_df: pd.DataFrame) -> go.Figure:
    fig = px.imshow(
        corr_df,
        text_auto=".2f",
        zmin=-1,
        zmax=1,
        color_continuous_scale="RdBu",
    )
    return apply_plotly_theme(fig, "Numeric Feature Correlation Heatmap")


# ------------------------------------------------------------------------------
# Batch Export: Static Matplotlib/Seaborn PNGs & Interactive Plotly HTMLs
# ------------------------------------------------------------------------------
def generate_all_charts(lines_df: pd.DataFrame | None = None) -> dict[str, list[Path]]:
    """Generate and save static PNG and interactive HTML charts under `data/exports/charts/`."""
    paths = get_paths()
    static_dir = paths.exports_dir / "charts" / "static"
    interactive_dir = paths.exports_dir / "charts" / "interactive"
    static_dir.mkdir(parents=True, exist_ok=True)
    interactive_dir.mkdir(parents=True, exist_ok=True)

    if lines_df is None:
        lines_df = fetch_order_lines()

    orders_df = fetch_orders_summary()
    payments_df = fetch_raw_table("payments")
    products_df = fetch_raw_table("products")

    monthly_df = analyze_monthly_sales(lines_df)
    yearly_df = analyze_yearly_sales(lines_df)
    cat_df = analyze_sales_by_category(lines_df)
    prod_df = analyze_product_performance(lines_df, products_df)
    top_bottom = get_top_and_bottom_products(prod_df, n=10)
    regional_df = analyze_regional_performance(lines_df)
    status_df = analyze_order_statuses(orders_df)
    pay_method_df = analyze_payment_methods(payments_df, set(orders_df["order_id"].tolist()))
    _, rfm_summary = compute_rfm_segmentation(lines_df)
    cohort_df = analyze_customer_retention_cohorts(lines_df)
    corr_df = compute_correlation_matrix(lines_df)

    interactive_paths: list[Path] = []
    plotly_jobs = {
        "monthly_revenue_trend.html": build_monthly_revenue_plotly(monthly_df),
        "yearly_revenue_profit.html": build_yearly_revenue_profit_plotly(yearly_df),
        "top_10_products.html": build_top_products_plotly(top_bottom["top_revenue"]),
        "category_performance.html": build_category_performance_plotly(cat_df),
        "rfm_segmentation.html": build_rfm_segmentation_plotly(rfm_summary),
        "regional_performance.html": build_regional_performance_plotly(regional_df),
        "order_status_distribution.html": build_order_status_plotly(status_df),
        "payment_methods_analysis.html": build_payment_method_plotly(pay_method_df),
        "cohort_retention_heatmap.html": build_cohort_retention_plotly(cohort_df),
        "correlation_heatmap.html": build_correlation_plotly(corr_df),
    }
    for fname, fig in plotly_jobs.items():
        out = interactive_dir / fname
        fig.write_html(str(out), include_plotlyjs="cdn")
        interactive_paths.append(out)

    static_paths: list[Path] = []

    # 1. Monthly & Yearly Revenue Trends (Matplotlib)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].plot(monthly_df["year_month"], monthly_df["realized_revenue"], color=PALETTE.secondary, linewidth=2, label="Monthly")
    axes[0].plot(monthly_df["year_month"], monthly_df["rolling_3m_avg_revenue"], color=PALETTE.accent, linestyle="--", linewidth=2, label="3M Avg")
    axes[0].set_title("Monthly Realized Revenue", fontweight="bold", color=PALETTE.primary)
    axes[0].tick_params(axis="x", rotation=45)
    step = max(1, len(monthly_df) // 10)
    axes[0].set_xticks(monthly_df["year_month"].iloc[::step])
    axes[0].yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    axes[0].legend()

    x_yrs = yearly_df["year"].astype(str)
    axes[1].bar(x_yrs, yearly_df["realized_revenue"], color=PALETTE.primary, width=0.45, label="Revenue")
    axes[1].bar(x_yrs, yearly_df["realized_profit"], color=PALETTE.accent, width=0.45, label="Profit")
    axes[1].set_title("Yearly Revenue & Profit", fontweight="bold", color=PALETTE.primary)
    axes[1].yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    axes[1].legend()
    plt.tight_layout()
    p1 = static_dir / "monthly_yearly_revenue_trend.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    static_paths.append(p1)

    # 2. Category Revenue & Profit
    fig, ax = plt.subplots(figsize=(10, 5))
    cat_plot = cat_df.sort_values("realized_revenue", ascending=True)
    y_pos = range(len(cat_plot))
    ax.barh([y + 0.18 for y in y_pos], cat_plot["realized_revenue"], height=0.35, color=PALETTE.secondary, label="Revenue")
    ax.barh([y - 0.18 for y in y_pos], cat_plot["realized_profit"], height=0.35, color=PALETTE.accent, label="Profit")
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(cat_plot["category"])
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.set_title("Category Revenue vs Profit", fontweight="bold", color=PALETTE.primary)
    ax.legend()
    plt.tight_layout()
    p2 = static_dir / "category_revenue_profit.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    static_paths.append(p2)

    # 3. Top & Bottom Products
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    top10 = top_bottom["top_revenue"].sort_values("realized_revenue", ascending=True)
    bot10 = top_bottom["bottom_revenue"].sort_values("realized_revenue", ascending=True)
    axes[0].barh(top10["product_name"], top10["realized_revenue"], color=PALETTE.primary)
    axes[0].set_title("Top 10 Revenue Products", fontweight="bold", color=PALETTE.primary)
    axes[0].xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    axes[1].barh(bot10["product_name"], bot10["realized_revenue"], color=PALETTE.negative)
    axes[1].set_title("Bottom 10 Products by Revenue", fontweight="bold", color=PALETTE.primary)
    axes[1].xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    plt.tight_layout()
    p3 = static_dir / "top_bottom_products.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    static_paths.append(p3)

    # 4. Regional & RFM Segmentation
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    sns.barplot(data=regional_df, x="region", y="realized_revenue", color=PALETTE.secondary, ax=axes[0])
    axes[0].set_title("Regional Realized Revenue", fontweight="bold", color=PALETTE.primary)
    axes[0].yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    sns.barplot(data=rfm_summary, x="rfm_segment", y="total_segment_revenue", color=PALETTE.accent, ax=axes[1])
    axes[1].set_title("RFM Segment Revenue", fontweight="bold", color=PALETTE.primary)
    axes[1].tick_params(axis="x", rotation=20)
    axes[1].yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    plt.tight_layout()
    p4 = static_dir / "regional_and_rfm.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    static_paths.append(p4)

    # 5. Order Status & Payment Methods
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    axes[0].pie(status_df["order_count"], labels=status_df["order_status"], autopct="%1.1f%%", startangle=140)
    axes[0].set_title("Order Status Distribution", fontweight="bold", color=PALETTE.primary)
    sns.barplot(data=pay_method_df, y="payment_method", x="total_attempts", color=PALETTE.primary, ax=axes[1])
    axes[1].set_title("Payment Method Volume", fontweight="bold", color=PALETTE.primary)
    plt.tight_layout()
    p5 = static_dir / "order_status_payment_methods.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    static_paths.append(p5)

    # 6. Cohort Retention Heatmap (Seaborn)
    pivot_cohort = cohort_df.pivot(index="cohort_year", columns="year_offset", values="retention_rate_pct").fillna(0)
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.heatmap(pivot_cohort, annot=True, fmt=".1f", cmap="Blues", ax=ax)
    ax.set_title("Customer Cohort Retention Rate (%)", fontweight="bold", color=PALETTE.primary)
    ax.set_xlabel("Years After First Completed Purchase")
    ax.set_ylabel("Cohort Year")
    plt.tight_layout()
    p6 = static_dir / "cohort_retention_heatmap.png"
    fig.savefig(p6, dpi=150)
    plt.close(fig)
    static_paths.append(p6)

    # 7. Correlation Heatmap (Seaborn)
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(corr_df, annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax)
    ax.set_title("Feature Correlation Matrix", fontweight="bold", color=PALETTE.primary)
    plt.tight_layout()
    p7 = static_dir / "correlation_heatmap.png"
    fig.savefig(p7, dpi=150)
    plt.close(fig)
    static_paths.append(p7)

    return {"static": static_paths, "interactive": interactive_paths}
