"""Manual and automatic sensor simulation page for Hydronex."""

from __future__ import annotations

import time
from datetime import datetime

import streamlit as st

from backend.config import SCENARIO_PRESETS, SEVERITY_LABELS
from backend.monitoring import MonitoringService
from backend.network_model import NetworkTopology
from database.repository import HydronexRepository
from frontend.components import (
    get_palette,
    get_severity_color,
    render_kpi_card,
    render_page_header,
    severity_badge_html,
)


def _display_balance_outcome(balance) -> None:
    p = get_palette()
    cols = st.columns(len(balance.road_results) or 1)
    for col, r in zip(cols, balance.road_results):
        color = get_severity_color(r.severity)
        with col:
            st.markdown(
                f"""
                <div class="hx-card" style="border-top:4px solid {color};">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:0.4rem;">
                        <b style="color:{p['text']};">{r.road_name}</b>
                        {severity_badge_html(r.severity)}
                    </div>
                    <div style="font-size:0.84rem; color:{p['text_muted']}; margin-top:0.45rem;">
                        Inlet: <b style="color:{p['text']};">{r.inlet_flow_lpm:.2f}</b> | Supply: <b style="color:{p['text']};">{r.consumed_flow_lpm:.2f}</b><br/>
                        Outlet: <b style="color:{p['text']};">{r.outlet_flow_lpm:.2f}</b><br/>
                        <b style="color:{color};">Δ = {r.imbalance_lpm:+.2f} L/min ({r.loss_pct:+.1f}%)</b>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_simulation_ui(
    repo: HydronexRepository, monitoring: MonitoringService
) -> None:
    p = get_palette()
    render_page_header(
        "Sensor Simulation Studio",
        "Run automatic diurnal monitoring, inject leaks, test scenarios, or manually override individual sensors.",
        eyebrow="Monitoring · Simulation",
    )

    topology = NetworkTopology.from_repository(repo)
    roads = topology.roads
    road_code_to_name = {r.code: r.name for r in roads}
    road_codes = [r.code for r in roads]

    tab_auto, tab_manual, tab_scenarios = st.tabs(
        ["⚙️ Automatic & Continuous", "🎛️ Manual Sensor Override", "🧪 Scenario Presets"]
    )

    # Tab 1: Automatic & Continuous simulation
    with tab_auto:
        c1, c2, c3 = st.columns(3)
        with c1:
            use_diurnal = st.checkbox("Use diurnal demand curve", value=True)
            hour_val = st.slider(
                "Simulated hour of day",
                min_value=0,
                max_value=23,
                value=datetime.now().hour,
                disabled=not use_diurnal,
            )
        with c2:
            noise_scale = st.slider("Sensor noise multiplier", 0.0, 3.0, 1.0, step=0.1)
            outlet_ratio = st.slider(
                "End-outlet ratio", 0.08, 0.45, monitoring.get_outlet_ratio(), step=0.02
            )
        with c3:
            steps = st.number_input("Batch cycles to run", 1, 24, 1)
            auto_alerts = st.checkbox("Raise alerts automatically", value=True)

        st.markdown("#### Optional Leak Injection")
        leak_roads = st.multiselect(
            "Select road(s) to inject leak",
            road_codes,
            format_func=lambda c: road_code_to_name.get(c, c),
        )
        injected_leaks: dict[str, float] = {}
        if leak_roads:
            l_cols = st.columns(len(leak_roads))
            for col, code in zip(l_cols, leak_roads):
                r_name = road_code_to_name.get(code, code)
                with col:
                    injected_leaks[code] = st.slider(
                        f"Leak on {r_name} (L/min)",
                        min_value=-20.0,
                        max_value=50.0,
                        value=16.0,
                        step=0.5,
                        key=f"sim_leak_{code}",
                    )

        b1, b2 = st.columns([1.2, 1.8])
        with b1:
            if st.button("▶ Run Simulation Batch", type="primary", use_container_width=True):
                last_res = None
                for i in range(int(steps)):
                    sim_h = (hour_val + i) % 24 if use_diurnal else None
                    last_res = monitoring.run_auto_cycle(
                        hour=sim_h,
                        noise_scale=noise_scale,
                        outlet_ratio=outlet_ratio,
                        injected_leaks=injected_leaks,
                        use_diurnal=use_diurnal,
                        create_alerts=auto_alerts,
                    )
                st.success(f"Executed {int(steps)} cycle(s). Latest batch: `{last_res['batch_id']}`")
                _display_balance_outcome(last_res["balance"])
        with b2:
            live_mode = st.toggle(
                "Continuous Live Monitoring (auto-ticks every few seconds)",
                value=False,
                key="hx_live_toggle",
            )
            interval_s = st.slider("Live interval (seconds)", 2, 15, 4, disabled=not live_mode)

        if live_mode:
            live_res = monitoring.run_auto_cycle(
                hour=hour_val if use_diurnal else None,
                noise_scale=noise_scale,
                outlet_ratio=outlet_ratio,
                injected_leaks=injected_leaks,
                use_diurnal=use_diurnal,
                create_alerts=auto_alerts,
            )
            st.info(f"Live tick active — batch `{live_res['batch_id']}` at {live_res['timestamp']}")
            _display_balance_outcome(live_res["balance"])
            time.sleep(interval_s)
            st.rerun()

    # Tab 2: Manual sensor override
    with tab_manual:
        st.caption(
            "Adjust individual virtual sensor flows below. Mass balance updates live before you commit."
        )
        snapshot = monitoring.get_latest_snapshot()
        baseline = snapshot["readings_by_code"]

        manual_values: dict[str, float] = {}
        for road in roads:
            with st.expander(f"🛣️ {road.name}", expanded=(road.x_order == 1)):
                in_col, out_col = st.columns(2)
                with in_col:
                    for s in road.inlet_sensors:
                        default_v = float(baseline.get(s.sensor_code, 90.0))
                        manual_values[s.sensor_code] = st.number_input(
                            f"Inlet · {s.name} (L/min)",
                            min_value=0.0,
                            max_value=500.0,
                            value=round(default_v, 2),
                            step=0.5,
                            key=f"man_{s.sensor_code}",
                        )
                with out_col:
                    for s in road.outlet_sensors:
                        default_v = float(baseline.get(s.sensor_code, 18.0))
                        manual_values[s.sensor_code] = st.number_input(
                            f"Outlet · {s.name} (L/min)",
                            min_value=0.0,
                            max_value=300.0,
                            value=round(default_v, 2),
                            step=0.5,
                            key=f"man_{s.sensor_code}",
                        )

                if road.buildings:
                    b_cols = st.columns(min(5, len(road.buildings)))
                    for idx, b in enumerate(road.buildings):
                        if not b.sensor:
                            continue
                        with b_cols[idx % len(b_cols)]:
                            default_v = float(baseline.get(b.sensor.sensor_code, b.base_demand_lpm))
                            manual_values[b.sensor.sensor_code] = st.number_input(
                                b.name,
                                min_value=0.0,
                                max_value=200.0,
                                value=round(default_v, 2),
                                step=0.5,
                                key=f"man_{b.sensor.sensor_code}",
                            )

        preview = monitoring.preview_manual_balance(manual_values)
        st.markdown("#### Live Mass Balance Preview")
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            render_kpi_card("Total Inlet", f"{preview.total_inlet_lpm:.2f} L/min", accent=p["primary"])
        with k2:
            render_kpi_card("Total Supply", f"{preview.total_consumed_lpm:.2f} L/min", accent=p["accent_azure"])
        with k3:
            render_kpi_card("Total Outlet", f"{preview.total_outlet_lpm:.2f} L/min", accent=p["accent_cobalt"])
        with k4:
            render_kpi_card(
                "System Imbalance",
                f"{preview.total_imbalance_lpm:+.2f} L/min",
                f"{preview.system_loss_pct:+.1f}% · {SEVERITY_LABELS.get(preview.worst_severity, '')}",
                accent=get_severity_color(preview.worst_severity),
            )

        _display_balance_outcome(preview)

        if st.button("💾 Submit Manual Readings & Run Detection", type="primary"):
            res = monitoring.run_manual_cycle(
                manual_readings=manual_values,
                is_injected_leak=(preview.active_leak_count > 0),
                create_alerts=True,
            )
            st.success(f"Manual batch `{res['batch_id']}` saved and analyzed.")
            if res["created_alert_ids"]:
                st.warning(f"Alert(s) updated/created: {len(res['created_alert_ids'])}")

    # Tab 3: Scenario presets
    with tab_scenarios:
        st.caption("One-click operational and fault scenarios to test Hydronex detection.")
        outcomes = []
        cols = st.columns(2)
        for idx, (name, cfg) in enumerate(SCENARIO_PRESETS.items()):
            with cols[idx % 2]:
                st.markdown(
                    f"""
                    <div class="hx-card" style="border-left:4px solid {p['primary']};">
                        <div style="font-weight:700; font-size:1.0rem; color:{p['text']};">{name}</div>
                        <div style="font-size:0.84rem; color:{p['text_muted']}; margin:0.35rem 0 0.25rem 0;">{cfg['description']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(f"Run: {name}", key=f"preset_{idx}", use_container_width=True):
                    res = monitoring.run_auto_cycle(
                        injected_leaks=cfg["leaks"],
                        fault_sensors=cfg["fault_sensors"],
                        create_alerts=True,
                    )
                    st.toast(f"Scenario '{name}' executed ({res['batch_id']})", icon="🧪")
                    outcomes.append((name, res))

        for name, res in outcomes:
            st.markdown(f"**Outcome — {name}** (`{res['batch_id']}`)")
            _display_balance_outcome(res["balance"])
