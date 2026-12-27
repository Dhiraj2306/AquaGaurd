"""Reusable Streamlit UI components and dual theme system for Hydronex.

Supports:
    - Light theme: crisp White & Blue
    - Dark theme: sleek Black & Blue
"""

from __future__ import annotations

import streamlit as st

from backend.config import APP_NAME, APP_SUBTITLE, APP_VERSION, SEVERITY_LABELS

THEME_PALETTES: dict[str, dict[str, str]] = {
    "light": {
        "name": "light",
        "bg_top": "#F6FAFF",
        "bg_bottom": "#ECF3FC",
        "header_bg": "rgba(246, 250, 255, 0.88)",
        "sidebar_bg": "#FFFFFF",
        "surface": "#FFFFFF",
        "surface_alt": "#F5F9FF",
        "surface_subtle": "#F8FBFF",
        "border": "#DCE8F7",
        "border_strong": "#BFD8FA",
        "sidebar_border": "#D7E5F5",
        "text": "#0F2942",
        "text_secondary": "#334E68",
        "text_muted": "#5C7696",
        "primary": "#1565C0",
        "primary_hover": "#0D4FA0",
        "primary_light": "#1E88E5",
        "primary_soft": "#E8F1FE",
        "primary_soft_hover": "#F0F6FE",
        "primary_text": "#0B4EA2",
        "accent_azure": "#0284C7",
        "accent_cobalt": "#2563EB",
        "brand_grad": "linear-gradient(135deg, #0A3871 0%, #1565C0 58%, #1E88E5 100%)",
        "brand_shadow": "0 10px 24px rgba(21, 101, 192, 0.24)",
        "btn_primary_grad": "linear-gradient(135deg, #1565C0 0%, #1E88E5 100%)",
        "btn_primary_hover": "linear-gradient(135deg, #0D4FA0 0%, #1565C0 100%)",
        "nav_active_grad": "linear-gradient(90deg, #E8F1FE 0%, #F2F7FF 100%)",
        "shadow_card": "0 4px 16px rgba(15, 52, 96, 0.05)",
        "shadow_hover": "0 10px 24px rgba(21, 101, 192, 0.11)",
        "plot_bg": "#F8FBFF",
        "plot_paper": "#FFFFFF",
        "plot_grid": "#E5EEF9",
        "plot_line": "#CFDFF2",
        "hover_bg": "#0F2942",
        "hover_fg": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "sev_normal": "#059669",
        "sev_minor": "#D97706",
        "sev_moderate": "#EA580C",
        "sev_critical": "#DC2626",
        "sev_anomaly": "#7C3AED",
        "node_reservoir": "#0A3871",
        "node_inlet": "#1565C0",
        "node_building": "#0284C7",
        "node_outlet": "#2563EB",
        "node_junction": "#64748B",
        "node_border": "#FFFFFF",
        "sankey_inlet": "rgba(21,101,192,0.34)",
        "sankey_supply": "rgba(2,132,199,0.36)",
        "sankey_outlet": "rgba(37,99,235,0.28)",
        "sankey_loss": "rgba(220,38,38,0.50)",
        "loss_fill": "rgba(220,38,38,0.10)",
        "bar_loss_fill": "rgba(220,38,38,0.42)",
        "color_scheme": "light",
    },
    "dark": {
        "name": "dark",
        "bg_top": "#05080F",
        "bg_bottom": "#0A111E",
        "header_bg": "rgba(6, 10, 18, 0.90)",
        "sidebar_bg": "#090E19",
        "surface": "#0E1626",
        "surface_alt": "#121D31",
        "surface_subtle": "#0B1220",
        "border": "#1E3150",
        "border_strong": "#2C4D7E",
        "sidebar_border": "#1B2C47",
        "text": "#EDF3FA",
        "text_secondary": "#C2D2E6",
        "text_muted": "#8AA2BF",
        "primary": "#3B82F6",
        "primary_hover": "#2563EB",
        "primary_light": "#60A5FA",
        "primary_soft": "#142744",
        "primary_soft_hover": "#152540",
        "primary_text": "#7CB5FF",
        "accent_azure": "#38BDF8",
        "accent_cobalt": "#60A5FA",
        "brand_grad": "linear-gradient(135deg, #06142B 0%, #0E3E82 55%, #1D6FE0 100%)",
        "brand_shadow": "0 10px 28px rgba(0, 0, 0, 0.55)",
        "btn_primary_grad": "linear-gradient(135deg, #1D4ED8 0%, #3B82F6 100%)",
        "btn_primary_hover": "linear-gradient(135deg, #1E40AF 0%, #2563EB 100%)",
        "nav_active_grad": "linear-gradient(90deg, #132A4A 0%, #0F203A 100%)",
        "shadow_card": "0 6px 20px rgba(0, 0, 0, 0.36)",
        "shadow_hover": "0 10px 26px rgba(37, 99, 235, 0.22)",
        "plot_bg": "#0A101D",
        "plot_paper": "#0E1626",
        "plot_grid": "#1B2C47",
        "plot_line": "#274066",
        "hover_bg": "#152946",
        "hover_fg": "#EDF3FA",
        "input_bg": "#0B1220",
        "sev_normal": "#10B981",
        "sev_minor": "#F59E0B",
        "sev_moderate": "#FB923C",
        "sev_critical": "#F87171",
        "sev_anomaly": "#A78BFA",
        "node_reservoir": "#1D6FE0",
        "node_inlet": "#3B82F6",
        "node_building": "#38BDF8",
        "node_outlet": "#60A5FA",
        "node_junction": "#64748B",
        "node_border": "#05080F",
        "sankey_inlet": "rgba(59,130,246,0.42)",
        "sankey_supply": "rgba(56,189,248,0.40)",
        "sankey_outlet": "rgba(96,165,250,0.34)",
        "sankey_loss": "rgba(248,113,113,0.58)",
        "loss_fill": "rgba(248,113,113,0.14)",
        "bar_loss_fill": "rgba(248,113,113,0.50)",
        "color_scheme": "dark",
    },
}


def get_active_theme() -> str:
    """Return active theme name ('light' or 'dark')."""
    theme = st.session_state.get("hx_theme", "light")
    return "dark" if theme == "dark" else "light"


def get_palette(theme: str | None = None) -> dict[str, str]:
    """Return active color palette tokens."""
    key = theme or get_active_theme()
    return THEME_PALETTES.get(key, THEME_PALETTES["light"])


def get_severity_color(severity: str, theme: str | None = None) -> str:
    """Return theme-aware accessible severity color."""
    p = get_palette(theme)
    mapping = {
        "normal": p["sev_normal"],
        "minor": p["sev_minor"],
        "moderate": p["sev_moderate"],
        "critical": p["sev_critical"],
        "sensor_anomaly": p["sev_anomaly"],
    }
    return mapping.get(severity, p["text_muted"])


def inject_custom_css(theme: str | None = None) -> None:
    """Apply the Hydronex Light (White & Blue) or Dark (Black & Blue) design system."""
    p = get_palette(theme)
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            color: {p['text']};
            color-scheme: {p['color_scheme']};
        }}

        /* Main app canvas */
        .stApp, [data-testid="stAppViewContainer"] {{
            background: linear-gradient(180deg, {p['bg_top']} 0%, {p['bg_bottom']} 100%) !important;
            color: {p['text']} !important;
        }}
        [data-testid="stHeader"] {{
            background: {p['header_bg']} !important;
            backdrop-filter: blur(8px);
            border-bottom: 1px solid {p['border']};
        }}
        [data-testid="stToolbar"] button,
        [data-testid="stHeader"] button {{
            color: {p['text_secondary']} !important;
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1440px;
        }}

        /* Text colors across markdown, captions, widget labels */
        .stMarkdown, .stMarkdown p, .stMarkdown li,
        [data-testid="stWidgetLabel"] label,
        [data-testid="stWidgetLabel"] p,
        [data-testid="stCheckbox"] label,
        [data-testid="stToggle"] label {{
            color: {p['text']} !important;
        }}
        [data-testid="stCaptionContainer"], .stCaption {{
            color: {p['text_muted']} !important;
        }}
        h1, h2, h3, h4 {{
            color: {p['text']} !important;
            font-weight: 700 !important;
            letter-spacing: -0.01em;
        }}

        /* ================= SIDEBAR ================= */
        [data-testid="stSidebar"] {{
            background: {p['sidebar_bg']} !important;
            border-right: 1px solid {p['sidebar_border']};
            box-shadow: 4px 0 24px rgba(0, 0, 0, 0.08);
        }}
        [data-testid="stSidebar"] > div:first-child {{
            padding-top: 0.9rem;
        }}
        [data-testid="stSidebarContent"] {{
            padding-left: 0.95rem;
            padding-right: 0.95rem;
        }}

        /* Brand card */
        .hx-brand {{
            background: {p['brand_grad']};
            border-radius: 16px;
            padding: 1.1rem 1.05rem;
            margin-bottom: 0.95rem;
            box-shadow: {p['brand_shadow']};
            position: relative;
            overflow: hidden;
            border: 1px solid rgba(255, 255, 255, 0.14);
        }}
        .hx-brand::after {{
            content: "";
            position: absolute;
            right: -24px;
            top: -28px;
            width: 96px;
            height: 96px;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.09);
        }}
        .hx-brand-row {{
            display: flex;
            align-items: center;
            gap: 0.7rem;
            position: relative;
            z-index: 1;
        }}
        .hx-logo-box {{
            width: 40px;
            height: 40px;
            border-radius: 11px;
            background: rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.28);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.25rem;
            flex-shrink: 0;
        }}
        .hx-brand-title {{
            font-size: 1.32rem;
            font-weight: 800;
            letter-spacing: 0.01em;
            color: #FFFFFF !important;
            margin: 0;
            line-height: 1.1;
        }}
        .hx-brand-tag {{
            font-size: 0.70rem;
            color: rgba(226, 240, 255, 0.92) !important;
            margin-top: 0.18rem;
            font-weight: 500;
        }}
        .hx-live-pill {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            margin-top: 0.82rem;
            padding: 0.24rem 0.65rem;
            border-radius: 999px;
            font-size: 0.70rem;
            font-weight: 600;
            color: #FFFFFF !important;
            background: rgba(255, 255, 255, 0.16);
            border: 1px solid rgba(255, 255, 255, 0.26);
            position: relative;
            z-index: 1;
        }}
        .hx-pulse-dot {{
            width: 7px;
            height: 7px;
            border-radius: 50%;
            display: inline-block;
        }}

        /* Sidebar section heading */
        .hx-nav-section {{
            font-size: 0.67rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: {p['text_muted']};
            margin: 0.85rem 0 0.38rem 0.3rem;
        }}

        /* Sidebar nav buttons */
        [data-testid="stSidebar"] div[data-testid="stButton"] > button,
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {{
            width: 100%;
            justify-content: flex-start !important;
            text-align: left !important;
            border-radius: 10px !important;
            padding: 0.56rem 0.85rem !important;
            font-size: 0.89rem !important;
            font-weight: 500 !important;
            margin-bottom: 0.12rem !important;
            border: 1px solid transparent !important;
            background: transparent !important;
            color: {p['text_secondary']} !important;
            box-shadow: none !important;
            transition: all 0.16s ease !important;
        }}
        [data-testid="stSidebar"] div[data-testid="stButton"] > button:hover,
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover {{
            background: {p['primary_soft_hover']} !important;
            color: {p['primary_text']} !important;
            border-color: {p['border']} !important;
            transform: translateX(2px);
        }}
        [data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"],
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {{
            background: {p['nav_active_grad']} !important;
            color: {p['primary_text']} !important;
            font-weight: 700 !important;
            border: 1px solid {p['border_strong']} !important;
            border-left: 4px solid {p['primary']} !important;
            box-shadow: {p['shadow_card']} !important;
        }}
        [data-testid="stSidebar"] div[data-testid="stButton"] > button p {{
            margin: 0 !important;
            width: 100%;
            text-align: left !important;
            color: inherit !important;
        }}

        /* Sidebar asset summary card */
        .hx-sidebar-stats {{
            background: {p['surface_alt']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 0.78rem 0.75rem;
            margin-top: 0.45rem;
        }}
        .hx-sidebar-stats-title {{
            font-size: 0.67rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: {p['text_muted']};
            margin-bottom: 0.55rem;
        }}
        .hx-mini-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 0.42rem;
            text-align: center;
        }}
        .hx-mini-tile {{
            background: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 9px;
            padding: 0.42rem 0.25rem;
        }}
        .hx-mini-num {{
            font-size: 1.02rem;
            font-weight: 800;
            color: {p['primary']};
            line-height: 1.1;
        }}
        .hx-mini-lbl {{
            font-size: 0.63rem;
            color: {p['text_muted']};
            font-weight: 600;
            text-transform: uppercase;
            margin-top: 0.14rem;
        }}
        .hx-sidebar-health {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 0.60rem;
            padding-top: 0.50rem;
            border-top: 1px solid {p['border']};
            font-size: 0.76rem;
            color: {p['text_secondary']};
        }}
        .hx-sidebar-footer {{
            margin-top: 0.68rem;
            padding: 0.60rem 0.65rem;
            border-radius: 10px;
            background: {p['surface_subtle']};
            border: 1px solid {p['border']};
            font-size: 0.71rem;
            color: {p['text_muted']};
            line-height: 1.45;
        }}
        .hx-sidebar-footer strong {{
            color: {p['text']};
        }}

        /* ================= PAGE HEADERS ================= */
        .hx-page-header {{
            background: {p['surface']};
            border: 1px solid {p['border']};
            border-left: 5px solid {p['primary']};
            border-radius: 14px;
            padding: 1.05rem 1.3rem;
            margin-bottom: 1.15rem;
            box-shadow: {p['shadow_card']};
        }}
        .hx-page-eyebrow {{
            font-size: 0.69rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: {p['primary']};
            margin-bottom: 0.22rem;
        }}
        .hx-page-header h1 {{
            font-size: 1.62rem;
            font-weight: 800;
            margin: 0;
            color: {p['text']} !important;
            line-height: 1.2;
        }}
        .hx-page-header p {{
            color: {p['text_muted']} !important;
            font-size: 0.90rem;
            margin: 0.28rem 0 0 0;
        }}

        /* ================= KPI CARDS ================= */
        .hx-kpi {{
            background: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 1.0rem 1.1rem;
            box-shadow: {p['shadow_card']};
            height: 100%;
            transition: transform 0.16s ease, box-shadow 0.16s ease;
        }}
        .hx-kpi:hover {{
            transform: translateY(-2px);
            box-shadow: {p['shadow_hover']};
        }}
        .hx-kpi-label {{
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: {p['text_muted']};
            margin-bottom: 0.38rem;
            font-weight: 700;
        }}
        .hx-kpi-value {{
            font-size: 1.50rem;
            font-weight: 800;
            color: {p['text']};
            line-height: 1.15;
            letter-spacing: -0.01em;
        }}
        .hx-kpi-sub {{
            font-size: 0.78rem;
            margin-top: 0.36rem;
            color: {p['text_muted']};
            font-weight: 500;
        }}

        /* ================= BANNERS, BADGES & CARDS ================= */
        .hx-banner {{
            border-radius: 12px;
            padding: 0.85rem 1.1rem;
            margin-bottom: 1.05rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.6rem;
            border: 1px solid {p['border']};
            font-size: 0.91rem;
            color: {p['text']};
            box-shadow: {p['shadow_card']};
        }}
        .hx-badge {{
            display: inline-block;
            padding: 0.20rem 0.62rem;
            border-radius: 999px;
            font-size: 0.69rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            white-space: nowrap;
        }}
        .hx-card {{
            background: {p['surface']};
            border: 1px solid {p['border']};
            border-radius: 12px;
            padding: 0.95rem 1.05rem;
            margin-bottom: 0.72rem;
            box-shadow: {p['shadow_card']};
            color: {p['text']};
        }}
        .hx-divider {{
            height: 1px;
            background: {p['border']};
            margin: 0.85rem 0;
        }}

        /* ================= MAIN AREA BUTTONS ================= */
        .stMain div[data-testid="stButton"] > button,
        [data-testid="stMain"] div[data-testid="stButton"] > button,
        .stMain button[data-testid="stBaseButton-secondary"],
        [data-testid="stMain"] button[data-testid="stBaseButton-secondary"],
        .stMain div[data-testid="stDownloadButton"] > button,
        [data-testid="stMain"] div[data-testid="stDownloadButton"] > button,
        .stMain div[data-testid="stFormSubmitButton"] > button,
        [data-testid="stMain"] div[data-testid="stFormSubmitButton"] > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid {p['border_strong']};
            background: {p['surface']};
            color: {p['primary_text']};
            box-shadow: {p['shadow_card']};
            transition: all 0.16s ease;
        }}
        .stMain div[data-testid="stButton"] > button:hover,
        [data-testid="stMain"] div[data-testid="stButton"] > button:hover,
        .stMain button[data-testid="stBaseButton-secondary"]:hover,
        [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
        .stMain div[data-testid="stDownloadButton"] > button:hover,
        [data-testid="stMain"] div[data-testid="stDownloadButton"] > button:hover {{
            border-color: {p['primary']};
            background: {p['primary_soft_hover']};
            color: {p['primary_text']};
            transform: translateY(-1px);
        }}
        .stMain div[data-testid="stButton"] > button[kind="primary"],
        [data-testid="stMain"] div[data-testid="stButton"] > button[kind="primary"],
        .stMain button[data-testid="stBaseButton-primary"],
        [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
        .stMain div[data-testid="stFormSubmitButton"] > button[kind="primary"],
        [data-testid="stMain"] div[data-testid="stFormSubmitButton"] > button[kind="primary"] {{
            background: {p['btn_primary_grad']} !important;
            color: #FFFFFF !important;
            border: none !important;
            box-shadow: 0 4px 14px rgba(37, 99, 235, 0.30) !important;
        }}
        .stMain div[data-testid="stButton"] > button[kind="primary"] p,
        [data-testid="stMain"] button[data-testid="stBaseButton-primary"] p {{
            color: #FFFFFF !important;
        }}
        .stMain div[data-testid="stButton"] > button[kind="primary"]:hover,
        [data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover {{
            background: {p['btn_primary_hover']} !important;
        }}

        /* ================= TABS, INPUTS, EXPANDERS, FORMS, TABLES ================= */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 0.35rem;
            background: {p['surface']};
            padding: 0.32rem;
            border-radius: 12px;
            border: 1px solid {p['border']};
            box-shadow: {p['shadow_card']};
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 9px;
            padding: 0.48rem 0.95rem;
            color: {p['text_secondary']} !important;
            font-weight: 600;
            font-size: 0.87rem;
        }}
        .stTabs [aria-selected="true"] {{
            background: {p['primary_soft']} !important;
            color: {p['primary_text']} !important;
        }}
        .stTabs [data-baseweb="tab-highlight"] {{
            background-color: {p['primary']} !important;
            height: 3px !important;
            border-radius: 999px;
        }}

        /* Native inputs & selects */
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-baseweb="base-input"] > input,
        [data-baseweb="textarea"] > textarea {{
            background-color: {p['input_bg']} !important;
            color: {p['text']} !important;
            border-color: {p['border']} !important;
        }}
        [data-baseweb="select"] span,
        [data-baseweb="select"] svg {{
            color: {p['text']} !important;
            fill: {p['text']} !important;
        }}
        [data-baseweb="popover"],
        [data-baseweb="menu"],
        [role="listbox"] {{
            background-color: {p['surface']} !important;
            color: {p['text']} !important;
            border: 1px solid {p['border']} !important;
        }}
        [role="option"] {{
            background-color: {p['surface']} !important;
            color: {p['text']} !important;
        }}
        [role="option"]:hover,
        [aria-selected="true"][role="option"] {{
            background-color: {p['primary_soft']} !important;
            color: {p['primary_text']} !important;
        }}

        [data-testid="stExpander"] {{
            background: {p['surface']} !important;
            border: 1px solid {p['border']} !important;
            border-radius: 12px !important;
            box-shadow: {p['shadow_card']};
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary span {{
            color: {p['text']} !important;
        }}
        [data-testid="stForm"] {{
            background: {p['surface']} !important;
            border: 1px solid {p['border']} !important;
            border-radius: 14px;
            padding: 1.15rem 1.2rem;
            box-shadow: {p['shadow_card']};
        }}
        [data-testid="stDataFrame"] {{
            background: {p['surface']} !important;
            border: 1px solid {p['border']};
            border-radius: 12px;
            overflow: hidden;
            box-shadow: {p['shadow_card']};
        }}
        [data-testid="stPlotlyChart"] {{
            background: {p['plot_paper']} !important;
            border: 1px solid {p['border']};
            border-radius: 14px;
            padding: 0.4rem 0.5rem 0.15rem 0.5rem;
            box-shadow: {p['shadow_card']};
        }}
        [data-testid="stAlert"] {{
            border-radius: 12px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand(counts: dict[str, int], worst_severity: str = "normal") -> None:
    """Render Hydronex royal-blue brand header card with live monitoring indicator."""
    dot_color = (
        "#4ADE80"
        if worst_severity == "normal"
        else "#FDE047"
        if worst_severity in ("minor", "moderate")
        else "#FCA5A5"
    )
    status_label = (
        "All Systems Normal"
        if worst_severity == "normal"
        else f"Status: {SEVERITY_LABELS.get(worst_severity, worst_severity.title())}"
    )
    st.markdown(
        f"""
        <div class="hx-brand">
            <div class="hx-brand-row">
                <div class="hx-logo-box">💧</div>
                <div>
                    <div class="hx-brand-title">{APP_NAME}</div>
                    <div class="hx-brand-tag">Smart Water Intelligence</div>
                </div>
            </div>
            <div class="hx-live-pill">
                <span class="hx-pulse-dot" style="background:{dot_color}; box-shadow:0 0 0 3px {dot_color}44;"></span>
                <span>{status_label}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_summary(counts: dict[str, int], last_timestamp: str | None = None) -> None:
    """Render crisp network asset summary tiles and system footer in the sidebar."""
    p = get_palette()
    open_alerts = counts.get("open_alerts", 0)
    alert_color = p["sev_critical"] if open_alerts > 0 else p["sev_normal"]
    ts_short = (
        last_timestamp.split(" ")[1]
        if last_timestamp and " " in last_timestamp
        else (last_timestamp or "—")
    )

    st.markdown(
        f"""
        <div class="hx-sidebar-stats">
            <div class="hx-sidebar-stats-title">Network Assets</div>
            <div class="hx-mini-grid">
                <div class="hx-mini-tile">
                    <div class="hx-mini-num">{counts.get('roads', 0)}</div>
                    <div class="hx-mini-lbl">Roads</div>
                </div>
                <div class="hx-mini-tile">
                    <div class="hx-mini-num">{counts.get('buildings', 0)}</div>
                    <div class="hx-mini-lbl">Bldgs</div>
                </div>
                <div class="hx-mini-tile">
                    <div class="hx-mini-num">{counts.get('sensors', 0)}</div>
                    <div class="hx-mini-lbl">Sensors</div>
                </div>
            </div>
            <div class="hx-sidebar-health">
                <span>Open Alerts</span>
                <strong style="color:{alert_color};">{open_alerts}</strong>
            </div>
            <div class="hx-sidebar-health" style="margin-top:0.35rem; padding-top:0.35rem;">
                <span>Open Tickets</span>
                <strong style="color:{p['primary']};">{counts.get('open_tickets', 0)}</strong>
            </div>
            <div class="hx-sidebar-health" style="margin-top:0.35rem; padding-top:0.35rem;">
                <span>Telemetry Batches</span>
                <strong>{counts.get('batches', 0)}</strong>
            </div>
        </div>
        <div class="hx-sidebar-footer">
            <strong>{APP_NAME} v{APP_VERSION}</strong> · Last tick: {ts_short}<br/>
            {APP_SUBTITLE}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str, eyebrow: str = "Hydronex Platform") -> None:
    st.markdown(
        f"""
        <div class="hx-page-header">
            <div class="hx-page-eyebrow">{eyebrow}</div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str, value: str, subtext: str = "", accent: str | None = None
) -> None:
    p = get_palette()
    border_accent = accent or p["primary"]
    st.markdown(
        f"""
        <div class="hx-kpi" style="border-top: 4px solid {border_accent};">
            <div class="hx-kpi-label">{label}</div>
            <div class="hx-kpi-value">{value}</div>
            <div class="hx-kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    color = get_severity_color(severity)
    label = SEVERITY_LABELS.get(severity, severity.replace("_", " ").title())
    return (
        f'<span class="hx-badge" style="color:{color}; '
        f'background:{color}1A; border:1px solid {color}55;">{label}</span>'
    )


def render_status_banner(
    worst_severity: str, suspected_roads: list[str], timestamp: str | None
) -> None:
    p = get_palette()
    color = get_severity_color(worst_severity)
    ts_text = f"Last reading: <b>{timestamp}</b>" if timestamp else "No telemetry yet"
    if worst_severity == "normal":
        msg = "All monitored roads are balanced within mass balance tolerance."
        icon = "✅"
    elif worst_severity == "sensor_anomaly":
        roads = ", ".join(suspected_roads)
        msg = f"Sensor calibration anomaly detected on: <b>{roads}</b>."
        icon = "🟣"
    else:
        roads = ", ".join(suspected_roads)
        label = SEVERITY_LABELS.get(worst_severity, worst_severity.title())
        msg = f"<b style='color:{color};'>{label}</b> suspected on: <b>{roads}</b>. Review Alerts & Network Map."
        icon = "🚨"

    st.markdown(
        f"""
        <div class="hx-banner" style="background:linear-gradient(90deg, {color}18 0%, {p['surface']} 100%); border-color:{color}55; border-left:4px solid {color};">
            <div>{icon} &nbsp; {msg}</div>
            <div style="color:{p['text_muted']}; font-size:0.82rem;">{ts_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def plotly_theme_layout(height: int = 360, title: str = "") -> dict:
    """Theme-aware Plotly layout supporting Light (White & Blue) and Dark (Black & Blue)."""
    p = get_palette()
    return dict(
        title=dict(
            text=f"<b>{title}</b>",
            font=dict(size=14, color=p["text"], family="Inter, sans-serif"),
            x=0.02,
            xanchor="left",
        )
        if title
        else None,
        height=height,
        paper_bgcolor=p["plot_paper"],
        plot_bgcolor=p["plot_bg"],
        font=dict(color=p["text_secondary"], size=12, family="Inter, sans-serif"),
        margin=dict(l=46, r=28, t=52 if title else 28, b=42),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=p["text_secondary"], size=11),
        ),
        xaxis=dict(
            gridcolor=p["plot_grid"],
            linecolor=p["plot_line"],
            zeroline=False,
            tickfont=dict(color=p["text_muted"]),
        ),
        yaxis=dict(
            gridcolor=p["plot_grid"],
            linecolor=p["plot_line"],
            zeroline=False,
            tickfont=dict(color=p["text_muted"]),
        ),
        hoverlabel=dict(
            bgcolor=p["hover_bg"],
            font_size=12,
            font_family="Inter, sans-serif",
            font_color=p["hover_fg"],
        ),
    )


# Backwards-compatible aliases
plotly_light_layout = plotly_theme_layout
plotly_dark_layout = plotly_theme_layout
