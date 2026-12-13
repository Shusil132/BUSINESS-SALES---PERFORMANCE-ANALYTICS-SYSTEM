"""Chart rendering helpers for the Streamlit BI dashboard.

Reuses canonical Plotly builders from `analytics.visualizations` and adds
page-specific interactive charts (daily, quarterly, Pareto, geo map) without
duplicating business calculations.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from analytics.visualizations import (
    PALETTE,
    apply_plotly_theme,
    build_category_performance_plotly,
    build_cohort_retention_plotly,
    build_correlation_plotly,
    build_monthly_revenue_plotly,
    build_order_status_plotly,
    build_payment_method_plotly,
    build_regional_performance_plotly,
    build_rfm_segmentation_plotly,
    build_top_products_plotly,
    build_yearly_revenue_profit_plotly,
)

# Verified latitude/longitude coordinates for the 20 Indian retail hub cities
CITY_COORDINATES: dict[str, tuple[float, float]] = {
    "Delhi": (28.6139, 77.2090),
    "Jaipur": (26.9124, 75.7873),
    "Lucknow": (26.8467, 80.9462),
    "Chandigarh": (30.7333, 76.7794),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Hyderabad": (17.3850, 78.4867),
    "Kochi": (9.9312, 76.2673),
    "Kolkata": (22.5726, 88.3639),
    "Bhubaneswar": (20.2961, 85.8245),
    "Patna": (25.5941, 85.1376),
    "Guwahati": (26.1445, 91.7362),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
    "Ahmedabad": (23.0225, 72.5714),
    "Surat": (21.1702, 72.8311),
    "Bhopal": (23.2599, 77.4126),
    "Indore": (22.7196, 75.8577),
    "Nagpur": (21.1458, 79.0882),
    "Raipur": (21.2514, 81.6296),
}


def build_daily_sales_plotly(daily_df: pd.DataFrame) -> go.Figure:
    fig = px.area(
        daily_df,
        x="order_date",
        y="realized_revenue",
        color_discrete_sequence=[PALETTE.secondary],
        labels={"order_date": "Date", "realized_revenue": "Revenue ($)"},
    )
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "Daily Realized Revenue Trend")


def build_quarterly_sales_plotly(quarterly_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=quarterly_df["quarter_label"],
            y=quarterly_df["realized_revenue"],
            name="Revenue",
            marker_color=PALETTE.primary,
        )
    )
    fig.add_trace(
        go.Bar(
            x=quarterly_df["quarter_label"],
            y=quarterly_df["realized_profit"],
            name="Profit",
            marker_color=PALETTE.accent,
        )
    )
    fig.update_layout(barmode="group")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return apply_plotly_theme(fig, "Quarterly Revenue & Profit")


def build_mom_growth_plotly(monthly_df: pd.DataFrame) -> go.Figure:
    plot_df = monthly_df.dropna(subset=["mom_growth_pct"]).copy()
    colors = [PALETTE.positive if v >= 0 else PALETTE.negative for v in plot_df["mom_growth_pct"]]
    fig = go.Figure(
        data=[
            go.Bar(
                x=plot_df["year_month"],
                y=plot_df["mom_growth_pct"],
                marker_color=colors,
                name="MoM Growth %",
            )
        ]
    )
    fig.update_yaxes(ticksuffix="%")
    return apply_plotly_theme(fig, "Month-over-Month Revenue Growth (%)")


def build_pareto_plotly(pareto_df: pd.DataFrame) -> go.Figure:
    top35 = pareto_df.head(35)
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=top35["product_name"],
            y=top35["realized_revenue"],
            name="Product Revenue ($)",
            marker_color=PALETTE.secondary,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=top35["product_name"],
            y=top35["cumulative_revenue_pct"],
            name="Cumulative %",
            yaxis="y2",
            mode="lines+markers",
            line=dict(color=PALETTE.accent, width=2),
        )
    )
    fig.update_layout(
        yaxis=dict(title="Revenue ($)", tickprefix="$"),
        yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 105], ticksuffix="%"),
    )
    fig.update_xaxes(tickangle=40)
    return apply_plotly_theme(fig, "Pareto 80/20 Revenue Concentration (Top 35 SKUs)", height=420)


def build_city_geo_map_plotly(cities_df: pd.DataFrame) -> go.Figure:
    """Render interactive Plotly geographic scatter map over verified city coordinates."""
    geo_df = cities_df.copy()
    geo_df["lat"] = geo_df["city"].map(lambda c: CITY_COORDINATES.get(c, (None, None))[0])
    geo_df["lon"] = geo_df["city"].map(lambda c: CITY_COORDINATES.get(c, (None, None))[1])
    geo_df = geo_df.dropna(subset=["lat", "lon"])

    fig = px.scatter_geo(
        geo_df,
        lat="lat",
        lon="lon",
        size="realized_revenue",
        color="region",
        hover_name="city",
        hover_data={
            "region": True,
            "completed_orders": True,
            "realized_revenue": ":$,.2f",
            "realized_profit": ":$,.2f",
            "lat": False,
            "lon": False,
        },
        size_max=28,
        color_discrete_sequence=[
            PALETTE.primary,
            PALETTE.secondary,
            PALETTE.accent,
            PALETTE.positive,
            PALETTE.warning,
        ],
    )
    fig.update_geos(
        scope="asia",
        center=dict(lat=22.0, lon=80.0),
        projection_scale=4.2,
        showcountries=True,
        countrycolor=PALETTE.border,
        showland=True,
        landcolor="#F1F5F9",
        showocean=True,
        oceancolor="#E0F2FE",
    )
    return apply_plotly_theme(fig, "Geographic Revenue Footprint Across Cities", height=440)


__all__ = [
    "build_category_performance_plotly",
    "build_city_geo_map_plotly",
    "build_cohort_retention_plotly",
    "build_correlation_plotly",
    "build_daily_sales_plotly",
    "build_mom_growth_plotly",
    "build_monthly_revenue_plotly",
    "build_order_status_plotly",
    "build_pareto_plotly",
    "build_payment_method_plotly",
    "build_quarterly_sales_plotly",
    "build_regional_performance_plotly",
    "build_rfm_segmentation_plotly",
    "build_top_products_plotly",
    "build_yearly_revenue_profit_plotly",
]
