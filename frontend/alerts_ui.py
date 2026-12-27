"""Alerts triage, resolution, and ticket escalation page for Hydronex."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.alert_manager import AlertManager
from backend.config import SEVERITY_LABELS
from database.repository import HydronexRepository
from frontend.components import (
    get_palette,
    get_severity_color,
    render_kpi_card,
    render_page_header,
    severity_badge_html,
)


def render_alerts_ui(repo: HydronexRepository) -> None:
    p = get_palette()
    render_page_header(
        "Leakage Alerts Center",
        "Triage detected deviations, acknowledge active incidents, resolve repaired leaks, or escalate to maintenance.",
        eyebrow="Operations · Incidents",
    )

    alert_mgr = AlertManager(repo)
    all_alerts = repo.list_alerts(limit=300)

    open_cnt = sum(1 for a in all_alerts if a["status"] == "open")
    ack_cnt = sum(1 for a in all_alerts if a["status"] == "acknowledged")
    res_cnt = sum(1 for a in all_alerts if a["status"] == "resolved")
    crit_cnt = sum(
        1 for a in all_alerts if a["severity"] == "critical" and a["status"] != "resolved"
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Open Alerts", str(open_cnt), "Needs triage", accent=p["sev_critical"] if open_cnt else p["sev_normal"])
    with k2:
        render_kpi_card("Acknowledged", str(ack_cnt), "Under investigation", accent=p["sev_minor"])
    with k3:
        render_kpi_card("Active Critical", str(crit_cnt), "High-priority bursts", accent=p["sev_critical"])
    with k4:
        render_kpi_card("Resolved", str(res_cnt), "Verified normal", accent=p["sev_normal"])

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    roads = repo.list_roads()
    f1, f2, f3 = st.columns(3)
    with f1:
        status_filter = st.selectbox("Status", ["All", "open", "acknowledged", "resolved"], index=0)
    with f2:
        sev_filter = st.selectbox(
            "Severity",
            ["All", "critical", "moderate", "minor", "sensor_anomaly"],
            format_func=lambda x: "All" if x == "All" else SEVERITY_LABELS.get(x, x),
        )
    with f3:
        road_options = {"All Roads": None}
        for r in roads:
            road_options[r["name"]] = r["id"]
        road_label = st.selectbox("Road", list(road_options.keys()))

    filtered = repo.list_alerts(
        status=None if status_filter == "All" else status_filter,
        severity=None if sev_filter == "All" else sev_filter,
        road_id=road_options[road_label],
        limit=200,
    )

    if not filtered:
        st.success("No alerts match the selected filters.")
        return

    for a in filtered:
        color = get_severity_color(a["severity"])
        loss_txt = (
            f"{a['loss_lpm']:.2f} L/min ({a['loss_pct']:.1f}%)"
            if a.get("loss_lpm") is not None
            else "N/A"
        )
        with st.container():
            st.markdown(
                f"""
                <div class="hx-card" style="border-left:4px solid {color};">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                        <div>
                            <strong style="font-size:1rem; color:{p['text']};">#{a['id']} · {a['title']}</strong>
                            <span style="color:{p['text_muted']}; font-size:0.82rem; margin-left:0.6rem;">{a['timestamp']}</span>
                        </div>
                        <div>
                            {severity_badge_html(a['severity'])}
                            <span class="hx-badge" style="color:{p['primary_text']}; background:{p['primary_soft']}; border:1px solid {p['border_strong']}; margin-left:0.35rem;">{a['status']}</span>
                        </div>
                    </div>
                    <p style="color:{p['text_secondary']}; font-size:0.88rem; margin:0.45rem 0 0.3rem 0;">{a['message']}</p>
                    <div style="font-size:0.8rem; color:{p['text_muted']};">
                        Road: <b style="color:{p['text']};">{a['road_name']}</b> · Est. Loss: <b style="color:{color};">{loss_txt}</b>
                        {f" · Ack by: <b style='color:{p['text']};'>{a['acknowledged_by']}</b>" if a.get('acknowledged_by') else ""}
                        {f" · Notes: {a['notes']}" if a.get('notes') else ""}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            ac1, ac2, ac3, ac4 = st.columns([1.2, 1.0, 1.0, 1.2])
            with ac1:
                note_val = st.text_input(
                    "Note",
                    placeholder="Optional triage note...",
                    label_visibility="collapsed",
                    key=f"alert_note_{a['id']}",
                )
            with ac2:
                if a["status"] == "open":
                    if st.button("Acknowledge", key=f"ack_{a['id']}", use_container_width=True):
                        alert_mgr.acknowledge_alert(a["id"], "Operator", note_val)
                        st.toast(f"Alert #{a['id']} acknowledged", icon="✅")
                        st.rerun()
                elif a["status"] == "resolved":
                    if st.button("Reopen", key=f"reopen_{a['id']}", use_container_width=True):
                        alert_mgr.reopen_alert(a["id"])
                        st.toast(f"Alert #{a['id']} reopened", icon="🔄")
                        st.rerun()
            with ac3:
                if a["status"] != "resolved":
                    if st.button("Mark Resolved", key=f"res_{a['id']}", use_container_width=True):
                        alert_mgr.resolve_alert(a["id"], note_val)
                        st.toast(f"Alert #{a['id']} resolved", icon="🟢")
                        st.rerun()
            with ac4:
                if a["status"] != "resolved":
                    if st.button(
                        "🛠 Escalate to Ticket",
                        key=f"esc_{a['id']}",
                        use_container_width=True,
                    ):
                        t_id = alert_mgr.escalate_to_ticket(
                            a, assigned_to="Field Unit", extra_notes=note_val
                        )
                        st.toast(f"Created maintenance ticket #{t_id}", icon="🛠️")
                        st.rerun()

    st.markdown("### Alert Log Table")
    df = pd.DataFrame(filtered)[
        ["id", "timestamp", "road_name", "severity", "status", "title", "loss_lpm", "loss_pct"]
    ].rename(columns={"road_name": "Road"})
    st.dataframe(df, use_container_width=True, hide_index=True)
