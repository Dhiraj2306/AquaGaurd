"""Interactive network topology visualization and Sankey flow view for Hydronex."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backend.config import SEVERITY_LABELS
from backend.monitoring import MonitoringService
from database.repository import HydronexRepository
from frontend.components import (
    get_palette,
    get_severity_color,
    plotly_theme_layout,
    render_page_header,
    render_status_banner,
    severity_badge_html,
)


def _build_topology_figure(topology, readings: dict[str, float], road_results_map: dict) -> go.Figure:
    p = get_palette()
    layout_data = topology.build_layout()
    nodes = layout_data["nodes"]
    edges = layout_data["edges"]
    node_idx = {n["id"]: n for n in nodes}

    fig = go.Figure()

    for edge in edges:
        src = node_idx[edge["source"]]
        tgt = node_idx[edge["target"]]
        r_code = edge.get("road_code")
        rr = road_results_map.get(r_code) if r_code else None
        color = get_severity_color(rr.severity) if rr else p["primary"]
        width = 4.5 if edge["kind"] in ("trunk", "main_pipe") else 2.0
        dash = "solid" if edge["kind"] != "service" else "dot"

        fig.add_trace(
            go.Scatter(
                x=[src["x"], tgt["x"]],
                y=[src["y"], tgt["y"]],
                mode="lines",
                line=dict(color=color, width=width, dash=dash),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    kind_styles = {
        "source": dict(size=30, symbol="diamond", color=p["node_reservoir"], name="Main Reservoir"),
        "inlet": dict(size=22, symbol="square", color=p["node_inlet"], name="Road Inlet Sensor"),
        "junction": dict(size=10, symbol="circle", color=p["node_junction"], name="Branch Junction"),
        "building": dict(size=18, symbol="circle", color=p["node_building"], name="Building Meter"),
        "outlet": dict(size=22, symbol="triangle-right", color=p["node_outlet"], name="End-Outlet Sensor"),
    }

    for kind, style in kind_styles.items():
        subset = [n for n in nodes if n["kind"] == kind]
        if not subset:
            continue
        xs, ys, texts, hovers, colors = [], [], [], [], []
        for n in subset:
            xs.append(n["x"])
            ys.append(n["y"])
            s_code = n.get("sensor_code")
            r_code = n.get("road_code")
            r_name = n.get("road_name", r_code or "")
            rr = road_results_map.get(r_code) if r_code else None
            flow_val = readings.get(s_code, 0.0) if s_code else None

            if kind == "source":
                texts.append("Main Reservoir")
                total_in = sum(r.inlet_flow_lpm for r in road_results_map.values())
                hovers.append(f"<b>Main Supply Reservoir</b><br>Total Inlet: {total_in:.2f} L/min")
                colors.append(style["color"])
            elif kind == "inlet":
                texts.append(f"{r_name}<br>In: {flow_val:.1f}" if flow_val is not None else r_name)
                c = get_severity_color(rr.severity) if rr else style["color"]
                status_txt = SEVERITY_LABELS.get(rr.severity, "Normal") if rr else "N/A"
                hovers.append(
                    f"<b>{r_name} Inlet</b><br>"
                    f"Sensor: {s_code}<br>Flow: {flow_val:.2f} L/min<br>"
                    f"Road Δ: {rr.imbalance_lpm:+.2f} L/min ({rr.loss_pct:+.1f}%)<br>"
                    f"Status: {status_txt}"
                )
                colors.append(c)
            elif kind == "outlet":
                texts.append(f"{r_name}<br>Out: {flow_val:.1f}" if flow_val is not None else r_name)
                c = get_severity_color(rr.severity) if rr else style["color"]
                hovers.append(
                    f"<b>{r_name} End Outlet</b><br>"
                    f"Sensor: {s_code}<br>Flow: {flow_val:.2f} L/min"
                )
                colors.append(c)
            elif kind == "building":
                b_name = n.get("building_name", n.get("building_code", ""))
                short_b = b_name if len(b_name) <= 14 else b_name[:12] + "…"
                texts.append(f"{short_b}<br>{flow_val:.1f}" if flow_val is not None else short_b)
                hovers.append(
                    f"<b>{b_name}</b> ({n.get('building_type', '').title()})<br>"
                    f"Road: {r_name}<br>"
                    f"Sensor: {s_code}<br>Supply: {flow_val:.2f} L/min"
                )
                colors.append(style["color"])
            else:
                texts.append("")
                hovers.append(f"Branch tee on {r_name}")
                colors.append(style["color"])

        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers+text" if kind != "junction" else "markers",
                text=texts,
                textposition="top center" if kind in ("inlet", "outlet", "source") else "bottom center",
                textfont=dict(size=10, color=p["text"]),
                hovertemplate="%{hovertext}<extra></extra>",
                hovertext=hovers,
                marker=dict(
                    size=style["size"],
                    symbol=style["symbol"],
                    color=colors,
                    line=dict(width=2.0, color=p["node_border"]),
                ),
                name=style["name"],
            )
        )

    n_roads = max(1, len(topology.roads))
    fig.update_layout(
        height=max(430, n_roads * 180),
        paper_bgcolor=p["plot_paper"],
        plot_bgcolor=p["plot_bg"],
        font=dict(color=p["text_secondary"], size=12, family="Inter, sans-serif"),
        margin=dict(l=24, r=24, t=36, b=24),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        hoverlabel=dict(bgcolor=p["hover_bg"], font_color=p["hover_fg"], font_size=12),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=p["text_secondary"], size=11),
        ),
    )
    return fig


def _build_sankey_figure(balance) -> go.Figure:
    p = get_palette()
    labels: list[str] = ["Main Reservoir"]
    sources: list[int] = []
    targets: list[int] = []
    values: list[float] = []
    link_colors: list[str] = []

    idx_map = {"Main Reservoir": 0}

    def _get_idx(name: str) -> int:
        if name not in idx_map:
            idx_map[name] = len(labels)
            labels.append(name)
        return idx_map[name]

    supplied_idx = _get_idx("Building Consumption")
    outlet_idx = _get_idx("End-Outlet Flow")
    loss_idx = _get_idx("Suspected Leakage / Loss")

    for r in balance.road_results:
        r_idx = _get_idx(r.road_name)
        if r.inlet_flow_lpm > 0:
            sources.append(0)
            targets.append(r_idx)
            values.append(round(r.inlet_flow_lpm, 2))
            link_colors.append(p["sankey_inlet"])
        if r.consumed_flow_lpm > 0:
            sources.append(r_idx)
            targets.append(supplied_idx)
            values.append(round(r.consumed_flow_lpm, 2))
            link_colors.append(p["sankey_supply"])
        if r.outlet_flow_lpm > 0:
            sources.append(r_idx)
            targets.append(outlet_idx)
            values.append(round(r.outlet_flow_lpm, 2))
            link_colors.append(p["sankey_outlet"])
        if r.imbalance_lpm > 0.5:
            sources.append(r_idx)
            targets.append(loss_idx)
            values.append(round(r.imbalance_lpm, 2))
            link_colors.append(p["sankey_loss"])

    fig = go.Figure(
        data=[
            go.Sankey(
                node=dict(
                    pad=18,
                    thickness=20,
                    line=dict(color=p["node_border"], width=1.5),
                    label=labels,
                    color=p["primary"],
                ),
                link=dict(
                    source=sources,
                    target=targets,
                    value=values,
                    color=link_colors,
                ),
            )
        ]
    )
    layout = plotly_theme_layout(height=360, title="System Flow Distribution (L/min)")
    fig.update_layout(**layout)
    return fig


def render_network_view(
    repo: HydronexRepository, monitoring: MonitoringService
) -> None:
    p = get_palette()
    render_page_header(
        "Interactive Network Map",
        "Dynamic topology schematic automatically adapting to newly added roads, buildings, and sensors.",
        eyebrow="Monitoring · Topology",
    )

    snapshot = monitoring.get_latest_snapshot()
    topology = snapshot["topology"]
    balance = snapshot["balance"]
    readings = snapshot["readings_by_code"]

    if balance is None:
        st.info("Run a monitoring cycle first to visualize live sensor flows.")
        return

    suspected_names = [r.road_name for r in balance.road_results if r.severity != "normal"]
    render_status_banner(balance.worst_severity, suspected_names, balance.timestamp)

    road_results_map = {r.road_code: r for r in balance.road_results}

    tab_map, tab_sankey, tab_sensors = st.tabs(
        ["🗺️ Topology Schematic", "🌊 Flow Sankey Diagram", "📡 Live Sensor Readings"]
    )

    with tab_map:
        fig = _build_topology_figure(topology, readings, road_results_map)
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("### Inspect a Road")
        road_codes = [r.code for r in topology.roads]
        selected_code = st.selectbox(
            "Select road to inspect",
            road_codes,
            format_func=lambda c: road_results_map[c].road_name,
        )
        rr = road_results_map[selected_code]
        road_node = topology.get_road_by_code(selected_code)
        color = get_severity_color(rr.severity)

        c1, c2 = st.columns([1.0, 1.4])
        with c1:
            st.markdown(
                f"""
                <div class="hx-card" style="border-left:4px solid {color};">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                        <h4 style="margin:0; color:{p['text']};">{rr.road_name}</h4>
                        {severity_badge_html(rr.severity)}
                    </div>
                    <p style="color:{p['text_secondary']}; font-size:0.86rem; margin-top:0.5rem;">{rr.description}</p>
                    <div style="font-size:0.84rem; color:{p['text_muted']};">
                        Pipe: <b style="color:{p['text']};">{road_node.length_m:.0f} m</b> · Ø{road_node.diameter_mm:.0f} mm · {road_node.material}<br/>
                        Suspected Zone: <b style="color:{p['text']};">{rr.suspected_zone}</b><br/>
                        Confidence: <b style="color:{p['primary']};">{rr.confidence*100:.0f}%</b> · Projected Loss: <b style="color:{color};">{rr.daily_projected_loss_l:,.0f} L/day</b>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c2:
            if road_node and road_node.buildings:
                b_rows = [
                    {
                        "Building": b.name,
                        "Type": b.building_type.title(),
                        "Sensor": b.sensor.sensor_code if b.sensor else "—",
                        "Base (L/min)": b.base_demand_lpm,
                        "Current (L/min)": readings.get(b.sensor.sensor_code, 0.0)
                        if b.sensor
                        else 0.0,
                        "Status": b.status.title(),
                    }
                    for b in road_node.buildings
                ]
                st.dataframe(pd.DataFrame(b_rows), use_container_width=True, hide_index=True)

    with tab_sankey:
        sankey_fig = _build_sankey_figure(balance)
        st.plotly_chart(sankey_fig, use_container_width=True)

    with tab_sensors:
        rows = []
        for s in topology.all_sensors:
            road_obj = next((r for r in topology.roads if r.id == s.road_id), None)
            rows.append(
                {
                    "Sensor Code": s.sensor_code,
                    "Name": s.name,
                    "Type": s.sensor_type.title(),
                    "Road": road_obj.name if road_obj else "—",
                    "Flow (L/min)": round(readings.get(s.sensor_code, 0.0), 2),
                    "Noise σ": s.noise_std,
                    "Offset": s.calibration_offset,
                    "Status": s.status.title(),
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
