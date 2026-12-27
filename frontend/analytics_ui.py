"""Historical analytics, NRW %, road ranking, and CSV exports for Hydronex."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from backend.analytics import AnalyticsService
from database.repository import HydronexRepository
from frontend.components import (
    get_palette,
    get_severity_color,
    plotly_theme_layout,
    render_kpi_card,
    render_page_header,
)


def render_analytics_ui(
    repo: HydronexRepository, analytics: AnalyticsService
) -> None:
    p = get_palette()
    render_page_header(
        "Historical Analytics & Reports",
        "Analyze Non-Revenue Water (NRW %), road-wise loss distribution, hourly demand profiles, and leak logs.",
        eyebrow="Operations · Analytics",
    )

    roads = repo.list_roads()
    f1, f2, f3 = st.columns([1.2, 1.2, 1.0])
    with f1:
        window_map = {
            "Last 24 Hours": 24,
            "Last 48 Hours": 48,
            "Last 7 Days": 168,
            "All History": None,
        }
        window_label = st.selectbox("Time Window", list(window_map.keys()), index=3)
        hours_back = window_map[window_label]
    with f2:
        road_opts = {"All Roads": None}
        for r in roads:
            road_opts[r["name"]] = r["id"]
        road_label = st.selectbox("Filter by Road", list(road_opts.keys()))
        road_id = road_opts[road_label]
    with f3:
        limit_batches = st.number_input("Max batches", 24, 1000, 250, step=24)

    kpis = analytics.get_kpis(
        limit_batches=int(limit_batches), road_id=road_id, hours_back=hours_back
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card(
            "Est. Volume Supplied",
            f"{kpis['total_inlet_l_est'] / 1000.0:,.1f} kL",
            f"{kpis['samples']} telemetry batches",
            accent=p["primary"],
        )
    with k2:
        render_kpi_card(
            "Est. Water Lost",
            f"{kpis['total_loss_l_est'] / 1000.0:,.1f} kL",
            f"Peak: {kpis['peak_loss_lpm']:.1f} L/min",
            accent=p["sev_critical"] if kpis["nrw_pct"] > 5 else p["sev_minor"],
        )
    with k3:
        render_kpi_card(
            "Non-Revenue Water",
            f"{kpis['nrw_pct']:.2f}%",
            f"Avg loss: {kpis['avg_loss_lpm']:+.2f} L/min",
            accent=p["sev_moderate"] if kpis["nrw_pct"] > 8 else p["sev_normal"],
        )
    with k4:
        render_kpi_card(
            "Est. Financial Impact",
            f"${kpis['est_cost_loss']:,.2f}",
            f"@ ${analytics.get_water_cost_per_kl():.2f} / kL",
            accent=p["sev_anomaly"],
        )
    with k5:
        render_kpi_card(
            "Leak Events Logged",
            str(kpis["leak_event_count"]),
            f"{kpis['critical_events']} critical",
            accent=p["accent_azure"],
        )

    st.markdown("<div style='height:0.8rem'></div>", unsafe_allow_html=True)

    ts_df = analytics.get_balance_timeseries(
        limit_batches=int(limit_batches), road_id=road_id, hours_back=hours_back
    )
    if not ts_df.empty:
        fig_ts = go.Figure()
        fig_ts.add_trace(
            go.Scatter(
                x=ts_df["timestamp"],
                y=ts_df["inlet_lpm"],
                name="Inlet (L/min)",
                line=dict(color=p["primary"], width=2.6),
            )
        )
        fig_ts.add_trace(
            go.Scatter(
                x=ts_df["timestamp"],
                y=ts_df["consumed_lpm"],
                name="Building Supply (L/min)",
                line=dict(color=p["accent_azure"], width=2.1),
            )
        )
        fig_ts.add_trace(
            go.Scatter(
                x=ts_df["timestamp"],
                y=ts_df["outlet_lpm"],
                name="End-Outlet (L/min)",
                line=dict(color=p["primary_light"], width=1.9),
            )
        )
        fig_ts.add_trace(
            go.Scatter(
                x=ts_df["timestamp"],
                y=ts_df["loss_lpm"],
                name="Net Imbalance / Loss (L/min)",
                line=dict(color=p["sev_critical"], width=2.2),
                fill="tozeroy",
                fillcolor=p["loss_fill"],
            )
        )
        fig_ts.update_layout(
            **plotly_theme_layout(height=370, title="Mass Balance History (L/min)")
        )
        st.plotly_chart(fig_ts, use_container_width=True)
    else:
        st.info("No historical telemetry matches this filter.")

    c1, c2 = st.columns(2)
    with c1:
        road_df = analytics.get_road_comparison(
            limit_batches=int(limit_batches), hours_back=hours_back
        )
        if not road_df.empty:
            fig_r = go.Figure()
            fig_r.add_trace(
                go.Bar(
                    x=road_df["road_name"],
                    y=road_df["avg_loss_lpm"].clip(lower=0),
                    name="Avg Loss (L/min)",
                    marker_color=p["primary"],
                )
            )
            fig_r.add_trace(
                go.Bar(
                    x=road_df["road_name"],
                    y=road_df["peak_loss_lpm"].clip(lower=0),
                    name="Peak Loss (L/min)",
                    marker_color=p["sev_critical"],
                )
            )
            layout = plotly_theme_layout(height=330, title="Road-Wise Loss Ranking")
            layout["barmode"] = "group"
            fig_r.update_layout(**layout)
            st.plotly_chart(fig_r, use_container_width=True)
        else:
            st.info("No road comparison data available.")

    with c2:
        hourly_df = analytics.get_hourly_profile(
            limit_batches=int(limit_batches), road_id=road_id
        )
        if not hourly_df.empty:
            fig_h = go.Figure()
            fig_h.add_trace(
                go.Scatter(
                    x=hourly_df["hour"],
                    y=hourly_df["inlet_lpm"],
                    name="Avg Inlet",
                    mode="lines+markers",
                    line=dict(color=p["primary"], width=2.4),
                    marker=dict(size=6, color=p["primary"]),
                )
            )
            fig_h.add_trace(
                go.Scatter(
                    x=hourly_df["hour"],
                    y=hourly_df["consumed_lpm"],
                    name="Avg Supply",
                    mode="lines+markers",
                    line=dict(color=p["accent_azure"], width=2.1),
                    marker=dict(size=6, color=p["accent_azure"]),
                )
            )
            layout = plotly_theme_layout(height=330, title="Diurnal Demand Profile (Hour 0–23)")
            layout["xaxis"]["dtick"] = 2
            fig_h.update_layout(**layout)
            st.plotly_chart(fig_h, use_container_width=True)
        else:
            st.info("No hourly profile data available.")

    st.subheader("Road Performance Summary")
    if not road_df.empty:
        show_road_df = road_df.drop(columns=["road_code"], errors="ignore").rename(
            columns={
                "road_name": "Road",
                "avg_inlet_lpm": "Avg Inlet (L/min)",
                "avg_consumed_lpm": "Avg Supply (L/min)",
                "avg_outlet_lpm": "Avg Outlet (L/min)",
                "avg_loss_lpm": "Avg Loss (L/min)",
                "avg_loss_pct": "Avg Loss (%)",
                "peak_loss_lpm": "Peak Loss (L/min)",
                "leak_events": "Leak Events",
            }
        )
        st.dataframe(show_road_df, use_container_width=True, hide_index=True)

    events_df = analytics.export_leak_events_df(road_id=road_id)
    if not events_df.empty:
        ev_c1, ev_c2 = st.columns([1.0, 1.8])
        with ev_c1:
            sev_counts = events_df["severity"].value_counts().reset_index()
            sev_counts.columns = ["severity", "count"]
            color_map = {
                s: get_severity_color(s) for s in sev_counts["severity"].unique()
            }
            fig_pie = px.pie(
                sev_counts,
                names="severity",
                values="count",
                color="severity",
                color_discrete_map=color_map,
                hole=0.48,
            )
            fig_pie.update_layout(**plotly_theme_layout(height=300, title="Events by Severity"))
            st.plotly_chart(fig_pie, use_container_width=True)
        with ev_c2:
            st.markdown("#### Recent Leak Events")
            show_cols = [
                c
                for c in [
                    "timestamp",
                    "road_name",
                    "severity",
                    "inlet_flow_lpm",
                    "loss_lpm",
                    "loss_pct",
                    "status",
                ]
                if c in events_df.columns
            ]
            st.dataframe(
                events_df[show_cols].rename(columns={"road_name": "Road"}).head(25),
                use_container_width=True,
                hide_index=True,
            )

    st.markdown("### Export Reports (CSV)")
    ex1, ex2, ex3 = st.columns(3)
    with ex1:
        st.download_button(
            "⬇ Mass Balance Time Series",
            data=ts_df.to_csv(index=False).encode("utf-8"),
            file_name="hydronex_mass_balance.csv",
            mime="text/csv",
            use_container_width=True,
            disabled=ts_df.empty,
        )
    with ex2:
        st.download_button(
            "⬇ Leak Events Log",
            data=events_df.to_csv(index=False).encode("utf-8") if not events_df.empty else b"",
            file_name="hydronex_leak_events.csv",
            mime="text/csv",
            use_container_width=True,
            disabled=events_df.empty,
        )
    with ex3:
        tickets_df = analytics.export_tickets_df()
        st.download_button(
            "⬇ Maintenance Tickets",
            data=tickets_df.to_csv(index=False).encode("utf-8") if not tickets_df.empty else b"",
            file_name="hydronex_maintenance_tickets.csv",
            mime="text/csv",
            use_container_width=True,
            disabled=tickets_df.empty,
        )
