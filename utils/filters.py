"""Validated sidebar filter controls shared across all Streamlit pages."""

from __future__ import annotations

from datetime import date
from typing import Any

import streamlit as st

from analytics.data_extraction import AnalyticsFilter
from database.connection import DatabaseConnectionError
from utils.helpers import cached_filter_options


def validate_date_range(
    start_d: date,
    end_d: date,
    min_d: date,
    max_d: date,
) -> tuple[date, date, str | None]:
    """Validate and clamp user-selected date range safely."""
    warning_msg: str | None = None
    clamped_start = max(min_d, min(max_d, start_d))
    clamped_end = max(min_d, min(max_d, end_d))
    if clamped_start > clamped_end:
        clamped_start, clamped_end = clamped_end, clamped_start
        warning_msg = "Start date was after end date; the range was automatically normalized."
    return clamped_start, clamped_end, warning_msg


def sanitize_selection(selected: list[str], allowed: list[str]) -> tuple[str, ...]:
    """Keep only allowlisted values to prevent invalid or injected filter inputs."""
    allowed_set = set(allowed)
    return tuple(item for item in selected if item in allowed_set)


def render_global_filters() -> AnalyticsFilter:
    """Render interactive sidebar filters and return a validated `AnalyticsFilter`."""
    try:
        options: dict[str, Any] = cached_filter_options()
    except DatabaseConnectionError:
        return AnalyticsFilter()

    min_d: date = options["min_date"]
    max_d: date = options["max_date"]
    all_regions: list[str] = options["regions"]
    all_categories: list[str] = options["categories"]
    all_statuses: list[str] = options["order_statuses"]

    st.sidebar.markdown("---")
    st.sidebar.markdown("#### Global Analytics Filters")

    date_input = st.sidebar.date_input(
        "Order Date Range",
        value=(min_d, max_d),
        min_value=min_d,
        max_value=max_d,
        key="global_date_range",
    )
    if isinstance(date_input, tuple) and len(date_input) == 2:
        raw_start, raw_end = date_input[0], date_input[1]
    elif isinstance(date_input, tuple) and len(date_input) == 1:
        raw_start = raw_end = date_input[0]
    else:
        raw_start = raw_end = date_input

    start_d, end_d, warn = validate_date_range(raw_start, raw_end, min_d, max_d)
    if warn:
        st.sidebar.warning(warn)

    selected_regions = st.sidebar.multiselect(
        "Regions",
        options=all_regions,
        default=[],
        placeholder="All Regions",
        key="global_regions",
    )
    selected_categories = st.sidebar.multiselect(
        "Product Categories",
        options=all_categories,
        default=[],
        placeholder="All Categories",
        key="global_categories",
    )
    selected_statuses = st.sidebar.multiselect(
        "Order Statuses",
        options=all_statuses,
        default=[],
        placeholder="All Statuses",
        key="global_statuses",
    )

    return AnalyticsFilter(
        start_date=start_d,
        end_date=end_d,
        regions=sanitize_selection(selected_regions, all_regions),
        categories=sanitize_selection(selected_categories, all_categories),
        order_statuses=sanitize_selection(selected_statuses, all_statuses),
    )


def get_active_filter() -> AnalyticsFilter:
    """Retrieve the active validated AnalyticsFilter stored by `app.py`."""
    active = st.session_state.get("active_filter")
    if isinstance(active, AnalyticsFilter):
        return active
    return AnalyticsFilter()
