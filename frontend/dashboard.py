"""Dashboard overview page for Hydronex."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backend.analytics import AnalyticsService
from backend.config import SEVERITY_LABELS
from backend.monitoring import MonitoringService
from database.repository import HydronexRepository
from frontend.components import (
    get_palette,
    get_severity_color,
    plotly_theme_layout,
    render_kpi_card,
    render_page_header,
    render_status_banner,
    severity_badge_html,
)


def render_dashboard(
    repo: HydronexRepository,
    monitoring: MonitoringService,
    analytics: AnalyticsService,
) -> None:
    p = get_palette()
    render_page_header(
        "Operations Dashboard",
        "Real-time mass balance overview across the entire Hydronex virtual sensor network.",
        eyebrow="Monitoring · Overview",
    )

    snapshot = monitoring.get_latest_snapshot()
    balance = snapshot["balance"]
    counts = snapshot["counts"]

    roads = repo.list_roads()
    road_code_to_name = {r["code"]: r["name"] for r in roads}
    road_codes = [r["code"] for r in roads]

    # Quick action bar
    q1, q2, q3, q4 = st.columns([1.2, 1.2, 1.3, 1.1])
    with q1:
        if st.button("▶ Run Monitoring Cycle", use_container_width=True, type="primary"):
            res = monitoring.run_auto_cycle()
            st.toast(f"Cycle complete: {res['batch_id']}", icon="💧")
            st.rerun()
    with q2:
        target_road = st.selectbox(
            "Target road",
            road_codes,
            index=0 if road_codes else None,
            format_func=lambda c: road_code_to_name.get(c, c),
            label_visibility="collapsed",
            key="dash_quick_road",
        )
    with q3:
        if st.button("🚨 Inject Test Leak (20 L/min)", use_container_width=True):
            if target_road:
                monitoring.run_auto_cycle(injected_leaks={target_road: 20.0})
                r_name = road_code_to_name.get(target_road, target_road)
                st.toast(f"Injected 20 L/min test leak on {r_name}", icon="🚨")
                st.rerun()
    with q4:
        if st.button("🔄 Refresh View", use_container_width=True):
            st.rerun()

    if balance is None:
        st.info("No sensor telemetry available yet. Click **Run Monitoring Cycle** to begin.")
        return

    suspected_names = [r.road_name for r in balance.road_results if r.severity != "normal"]
    render_status_banner(balance.worst_severity, suspected_names, balance.timestamp)

    # Top KPI row
    k1, k2, k3, k4, k5 = st.columns(5)
    loss_accent = get_severity_color(balance.worst_severity)
    with k1:
        render_kpi_card(
            "Total Inlet Flow",
            f"{balance.total_inlet_lpm:.1f} L/min",
            f"{counts['roads']} monitored roads",
            accent=p["primary"],
        )
    with k2:
        render_kpi_card(
            "Building Supply",
            f"{balance.total_consumed_lpm:.1f} L/min",
            f"{counts['buildings']} connected buildings",
            accent=p["accent_azure"],
        )
    with k3:
        render_kpi_card(
            "End-Outlet Flow",
            f"{balance.total_outlet_lpm:.1f} L/min",
            f"{counts['sensors']} virtual flow sensors",
            accent=p["accent_cobalt"],
        )
    with k4:
        render_kpi_card(
            "Net Water Loss",
            f"{balance.total_imbalance_lpm:+.1f} L/min",
            f"{balance.system_loss_pct:+.1f}% of inlet · {balance.total_daily_projected_loss_l:,.0f} L/d",
            accent=loss_accent,
        )
    with k5:
        render_kpi_card(
            "Open Alerts / Tickets",
            f"{counts['open_alerts']} / {counts['open_tickets']}",
            f"{balance.active_leak_count} road(s) leaking now",
            accent=p["sev_minor"] if counts["open_alerts"] > 0 else p["sev_normal"],
        )

    st.markdown("<div style='height:0.9rem'></div>", unsafe_allow_html=True)

    # Main 2-column layout: Balance Trend + Per-Road Health Cards
    left, right = st.columns([1.45, 1.0])
    with left:
        st.subheader("System Flow & Mass Balance Trend")
        ts_df = analytics.get_balance_timeseries(limit_batches=48)
        if not ts_df.empty:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=ts_df["timestamp"],
                    y=ts_df["inlet_lpm"],
                    name="Total Inlet",
                    mode="lines",
                    line=dict(color=p["primary"], width=2.8),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=ts_df["timestamp"],
                    y=ts_df["consumed_lpm"] + ts_df["outlet_lpm"],
                    name="Supplied + Outlet",
                    mode="lines",
                    line=dict(color=p["accent_azure"], width=2.2, dash="dash"),
                )
            )
            fig.add_trace(
                go.Bar(
                    x=ts_df["timestamp"],
                    y=ts_df["loss_lpm"].clip(lower=0),
                    name="Imbalance / Loss",
                    marker_color=p["bar_loss_fill"],
                    yaxis="y2",
                )
            )
            layout = plotly_theme_layout(height=360)
            layout["yaxis"]["title"] = "Flow (L/min)"
            layout["yaxis2"] = dict(
                title="Loss (L/min)",
                overlaying="y",
                side="right",
                showgrid=False,
                tickfont=dict(color=p["text_muted"]),
                range=[0, max(35.0, float(ts_df["loss_lpm"].max()) * 1.4)],
            )
            fig.update_layout(**layout)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No historical time series found.")

    with right:
        st.subheader("Per-Road Balance Status")
        for r in balance.road_results:
            color = get_severity_color(r.severity)
            badge = severity_badge_html(r.severity)
            st.markdown(
                f"""
                <div class="hx-card" style="border-left: 4px solid {color};">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                        <div style="font-weight:700; color:{p['text']};">{r.road_name}</div>
                        <div>{badge}</div>
                    </div>
                    <div style="display:flex; gap:1rem; margin-top:0.45rem; font-size:0.84rem; color:{p['text_muted']}; flex-wrap:wrap;">
                        <span>Inlet: <b style="color:{p['text']};">{r.inlet_flow_lpm:.1f}</b></span>
                        <span>Supply: <b style="color:{p['text']};">{r.consumed_flow_lpm:.1f}</b></span>
                        <span>Outlet: <b style="color:{p['text']};">{r.outlet_flow_lpm:.1f}</b></span>
                        <span style="color:{color};">Δ: <b>{r.imbalance_lpm:+.2f} L/min ({r.loss_pct:+.1f}%)</b></span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Bottom row: Road summary table + Active Alerts
    b_left, b_right = st.columns([1.25, 1.0])
    with b_left:
        st.subheader("Latest Road Mass Balance Breakdown")
        table_rows = [
            {
                "Road": r.road_name,
                "Inlet (L/min)": round(r.inlet_flow_lpm, 2),
                "Buildings (L/min)": round(r.consumed_flow_lpm, 2),
                "Outlet (L/min)": round(r.outlet_flow_lpm, 2),
                "Loss (L/min)": round(r.imbalance_lpm, 2),
                "Loss (%)": round(r.loss_pct, 1),
                "Confidence": f"{r.confidence * 100:.0f}%",
                "Status": SEVERITY_LABELS.get(r.severity, r.severity),
            }
            for r in balance.road_results
        ]
        st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

    with b_right:
        st.subheader("Recent Active Alerts")
        open_alerts = repo.list_alerts(status="open", limit=5)
        ack_alerts = repo.list_alerts(status="acknowledged", limit=3)
        recent = open_alerts + ack_alerts
        if not recent:
            st.success("No open or acknowledged alerts. Network looks healthy.")
        else:
            for a in recent[:5]:
                color = get_severity_color(a["severity"])
                st.markdown(
                    f"""
                    <div class="hx-card" style="border-left: 4px solid {color}; padding:0.75rem 0.95rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                            <strong style="font-size:0.88rem; color:{p['text']};">{a['title']}</strong>
                            {severity_badge_html(a['severity'])}
                        </div>
                        <div style="font-size:0.8rem; color:{p['text_muted']}; margin-top:0.25rem;">
                            {a['road_name']} · {a['timestamp']} · Status: <b style="color:{p['primary']};">{a['status'].title()}</b>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
