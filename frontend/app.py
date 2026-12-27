"""Streamlit entry point for Hydronex — Water Leakage Detection & Management System."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path when executed via `streamlit run frontend/app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from backend.analytics import AnalyticsService
from backend.config import APP_NAME
from backend.monitoring import MonitoringService
from database.repository import HydronexRepository
from database.seed import ensure_seeded
from frontend.alerts_ui import render_alerts_ui
from frontend.analytics_ui import render_analytics_ui
from frontend.components import (
    get_active_theme,
    inject_custom_css,
    render_sidebar_brand,
    render_sidebar_summary,
)
from frontend.dashboard import render_dashboard
from frontend.management_ui import render_management_ui
from frontend.network_view import render_network_view
from frontend.simulation_ui import render_simulation_ui


def _bootstrap_services() -> tuple[HydronexRepository, MonitoringService, AnalyticsService]:
    ensure_seeded()
    repo = HydronexRepository()
    monitoring = MonitoringService(repo)
    analytics = AnalyticsService(repo)
    return repo, monitoring, analytics


def _render_sidebar_nav(
    counts: dict[str, int], worst_severity: str, last_ts: str | None
) -> str:
    """Render structured dual-theme sidebar navigation with a Light/Dark switcher."""
    if "hx_active_page" not in st.session_state:
        st.session_state["hx_active_page"] = "dashboard"

    active = st.session_state["hx_active_page"]
    current_theme = get_active_theme()
    open_alerts = counts.get("open_alerts", 0)
    alerts_label = f"Alerts  •  {open_alerts} open" if open_alerts > 0 else "Alerts"

    nav_groups = [
        (
            "Monitoring",
            [
                ("dashboard", "Dashboard"),
                ("network", "Network Map"),
                ("simulation", "Simulation Studio"),
            ],
        ),
        (
            "Operations",
            [
                ("alerts", alerts_label),
                ("analytics", "Analytics & Reports"),
                ("management", "Management"),
            ],
        ),
    ]
    nav_icons = {
        "dashboard": "📊",
        "network": "🗺️",
        "simulation": "⚙️",
        "alerts": "🚨",
        "analytics": "📈",
        "management": "🛠️",
    }

    with st.sidebar:
        render_sidebar_brand(counts, worst_severity=worst_severity)

        for section_title, items in nav_groups:
            st.markdown(
                f"<div class='hx-nav-section'>{section_title}</div>",
                unsafe_allow_html=True,
            )
            for page_key, label in items:
                is_active = active == page_key
                icon = nav_icons[page_key]
                if st.button(
                    f"{icon}   {label}",
                    key=f"hx_nav_{page_key}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["hx_active_page"] = page_key
                    st.rerun()

        st.markdown(
            "<div class='hx-nav-section'>Appearance</div>",
            unsafe_allow_html=True,
        )
        tc1, tc2 = st.columns(2)
        with tc1:
            if st.button(
                "☀️ Light",
                key="hx_theme_light",
                type="primary" if current_theme == "light" else "secondary",
                use_container_width=True,
            ):
                if current_theme != "light":
                    st.session_state["hx_theme"] = "light"
                    st.rerun()
        with tc2:
            if st.button(
                "🌙 Dark",
                key="hx_theme_dark",
                type="primary" if current_theme == "dark" else "secondary",
                use_container_width=True,
            ):
                if current_theme != "dark":
                    st.session_state["hx_theme"] = "dark"
                    st.rerun()

        st.markdown("<div class='hx-divider'></div>", unsafe_allow_html=True)
        render_sidebar_summary(counts, last_timestamp=last_ts)

    return st.session_state["hx_active_page"]


def main() -> None:
    st.set_page_config(
        page_title=f"{APP_NAME} — Water Leakage Detection",
        page_icon="💧",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    if "hx_theme" not in st.session_state:
        st.session_state["hx_theme"] = "light"

    inject_custom_css(get_active_theme())

    repo, monitoring, analytics = _bootstrap_services()
    counts = repo.get_counts()
    snapshot = monitoring.get_latest_snapshot()
    balance = snapshot.get("balance")
    worst_severity = balance.worst_severity if balance else "normal"
    last_ts = snapshot.get("timestamp")

    active_page = _render_sidebar_nav(counts, worst_severity, last_ts)

    if active_page == "dashboard":
        render_dashboard(repo, monitoring, analytics)
    elif active_page == "network":
        render_network_view(repo, monitoring)
    elif active_page == "simulation":
        render_simulation_ui(repo, monitoring)
    elif active_page == "alerts":
        render_alerts_ui(repo)
    elif active_page == "analytics":
        render_analytics_ui(repo, analytics)
    elif active_page == "management":
        render_management_ui(repo)


if __name__ == "__main__":
    main()
