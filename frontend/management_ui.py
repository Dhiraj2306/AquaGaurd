"""Dynamic network expansion, sensor management, maintenance & settings UI."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.config import BUILDING_TYPES, DEFAULT_DEMAND_BY_TYPE, PIPE_MATERIALS
from backend.network_manager import NetworkManager
from database.repository import HydronexRepository
from database.seed import seed_database
from frontend.components import render_page_header


def render_management_ui(repo: HydronexRepository) -> None:
    render_page_header(
        "Network & Maintenance Management",
        "Dynamically expand roads, buildings, and virtual sensors without modifying the detection engine.",
        eyebrow="Operations · Administration",
    )

    net_mgr = NetworkManager(repo)
    tab_roads, tab_bldgs, tab_sensors, tab_tickets, tab_settings = st.tabs(
        [
            "🛣️ Roads",
            "🏢 Buildings",
            "📡 Sensors",
            "🛠️ Maintenance Tickets",
            "⚙️ Detection Settings",
        ]
    )

    # Tab 1: Roads
    with tab_roads:
        roads = repo.list_roads()
        if roads:
            st.dataframe(
                pd.DataFrame(roads)[
                    ["name", "code", "length_m", "diameter_mm", "material", "status", "description"]
                ].rename(columns={"name": "Road Name", "code": "Code"}),
                use_container_width=True,
                hide_index=True,
            )

        c1, c2 = st.columns([1.25, 1.0])
        with c1:
            st.subheader("Add New Road (Dynamic Expansion)")
            with st.form("add_road_form", clear_on_submit=True):
                r_name = st.text_input("Road Name", placeholder="e.g., Highland Boulevard")
                suggested_code = net_mgr.next_road_code()
                r_code = st.text_input("Internal Code (optional)", value=suggested_code)
                r_desc = st.text_input("Description", placeholder="Pipe zone description")
                rc1, rc2, rc3 = st.columns(3)
                with rc1:
                    r_len = st.number_input("Length (m)", 50.0, 5000.0, 520.0)
                with rc2:
                    r_dia = st.number_input("Diameter (mm)", 50.0, 1000.0, 200.0)
                with rc3:
                    r_mat = st.selectbox("Material", PIPE_MATERIALS)
                rc4, rc5 = st.columns(2)
                with rc4:
                    init_bldgs = st.number_input("Initial buildings to create", 0, 12, 2)
                with rc5:
                    def_type = st.selectbox("Default building type", BUILDING_TYPES)
                submitted = st.form_submit_button("➕ Add Road & Auto-Create Sensors", type="primary")
                if submitted:
                    try:
                        res = net_mgr.add_road(
                            name=r_name,
                            code=r_code,
                            description=r_desc,
                            length_m=r_len,
                            diameter_mm=r_dia,
                            material=r_mat,
                            initial_buildings=int(init_bldgs),
                            default_building_type=def_type,
                        )
                        st.success(
                            f"Added **{res['name']}** with "
                            f"{len(res['created_buildings'])} building(s) and "
                            f"{len(res['created_sensors'])} sensor(s)!"
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        with c2:
            st.subheader("Manage Existing Road")
            if roads:
                road_map = {r["name"]: r for r in roads}
                sel_label = st.selectbox("Select Road", list(road_map.keys()), key="mgr_road_sel")
                sel_road = road_map[sel_label]
                new_status = st.selectbox(
                    "Road Status",
                    ["active", "maintenance", "inactive"],
                    index=["active", "maintenance", "inactive"].index(sel_road["status"]),
                )
                if st.button("Update Road Status", use_container_width=True):
                    net_mgr.set_road_status(sel_road["id"], new_status)
                    st.toast(f"Updated {sel_road['name']} → {new_status}", icon="✅")
                    st.rerun()

                st.markdown("<div class='hx-divider'></div>", unsafe_allow_html=True)
                st.caption("Deleting a road removes its connected buildings and sensors.")
                if st.button(f"🗑 Delete {sel_road['name']}", use_container_width=True):
                    net_mgr.remove_road(sel_road["id"])
                    st.toast(f"Removed {sel_road['name']}", icon="🗑️")
                    st.rerun()

    # Tab 2: Buildings
    with tab_bldgs:
        roads = repo.list_roads()
        buildings = repo.list_buildings()
        if buildings:
            st.dataframe(
                pd.DataFrame(buildings)[
                    ["name", "road_name", "building_type", "base_demand_lpm", "occupants", "status"]
                ].rename(columns={"name": "Building", "road_name": "Road"}),
                use_container_width=True,
                hide_index=True,
            )

        c1, c2 = st.columns([1.25, 1.0])
        with c1:
            st.subheader("Add New Building")
            if roads:
                with st.form("add_building_form", clear_on_submit=True):
                    road_opts = {r["name"]: r["id"] for r in roads}
                    sel_road_lbl = st.selectbox("Target Road", list(road_opts.keys()))
                    target_road_id = road_opts[sel_road_lbl]
                    b_name = st.text_input("Building Name", placeholder="e.g., Horizon Towers")
                    bc1, bc2, bc3 = st.columns(3)
                    with bc1:
                        b_type = st.selectbox("Type", BUILDING_TYPES)
                    with bc2:
                        b_demand = st.number_input(
                            "Base Demand (L/min)",
                            0.0,
                            200.0,
                            float(DEFAULT_DEMAND_BY_TYPE.get("residential", 13.0)),
                            step=0.5,
                        )
                    with bc3:
                        b_occ = st.number_input("Occupants", 0, 5000, 45)
                    submitted = st.form_submit_button("➕ Add Building & Sensor", type="primary")
                    if submitted:
                        try:
                            res = net_mgr.add_building(
                                road_id=target_road_id,
                                name=b_name,
                                building_type=b_type,
                                base_demand_lpm=b_demand,
                                occupants=int(b_occ),
                            )
                            st.success(
                                f"Added **{res['name']}** and auto-created sensor `{res['sensor_code']}`."
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

        with c2:
            st.subheader("Edit / Remove Building")
            if buildings:
                b_map = {f"{b['name']} — {b['road_name']}": b for b in buildings}
                b_lbl = st.selectbox("Select Building", list(b_map.keys()))
                b_sel = b_map[b_lbl]
                upd_demand = st.number_input(
                    "Update Base Demand (L/min)",
                    0.0,
                    200.0,
                    float(b_sel["base_demand_lpm"]),
                    step=0.5,
                    key="upd_b_demand",
                )
                upd_status = st.selectbox(
                    "Building Status",
                    ["active", "inactive"],
                    index=0 if b_sel["status"] == "active" else 1,
                    key="upd_b_status",
                )
                if st.button("Save Building Changes", use_container_width=True):
                    repo.update_building(
                        b_sel["id"], base_demand_lpm=upd_demand, status=upd_status
                    )
                    st.toast(f"Updated {b_sel['name']}", icon="✅")
                    st.rerun()
                if st.button(f"🗑 Delete {b_sel['name']}", use_container_width=True):
                    net_mgr.remove_building(b_sel["id"])
                    st.toast(f"Deleted {b_sel['name']}", icon="🗑️")
                    st.rerun()

    # Tab 3: Sensors
    with tab_sensors:
        sensors = repo.list_sensors()
        if sensors:
            st.dataframe(
                pd.DataFrame(sensors)[
                    [
                        "sensor_code",
                        "name",
                        "sensor_type",
                        "road_name",
                        "building_name",
                        "noise_std",
                        "calibration_offset",
                        "status",
                    ]
                ].rename(columns={"road_name": "Road", "building_name": "Building"}),
                use_container_width=True,
                hide_index=True,
            )

        sc1, sc2 = st.columns(2)
        with sc1:
            st.subheader("Update Sensor Status / Calibration")
            if sensors:
                s_map = {f"{s['name']} ({s['sensor_code']})": s for s in sensors}
                s_lbl = st.selectbox("Select Sensor", list(s_map.keys()))
                s_sel = s_map[s_lbl]
                s_status = st.selectbox(
                    "Sensor Status",
                    ["active", "fault", "inactive"],
                    index=["active", "fault", "inactive"].index(s_sel["status"]),
                )
                s_noise = st.number_input("Noise σ", 0.0, 5.0, float(s_sel["noise_std"]), step=0.05)
                s_offset = st.number_input(
                    "Calibration Offset (L/min)",
                    -25.0,
                    25.0,
                    float(s_sel["calibration_offset"]),
                    step=0.5,
                )
                if st.button("Save Sensor Config", type="primary", use_container_width=True):
                    repo.update_sensor(
                        s_sel["id"],
                        status=s_status,
                        noise_std=s_noise,
                        calibration_offset=s_offset,
                    )
                    st.toast(f"Updated sensor {s_sel['name']}", icon="✅")
                    st.rerun()

        with sc2:
            st.subheader("Register Custom / IoT Sensor")
            roads = repo.list_roads()
            if roads:
                with st.form("add_sensor_form", clear_on_submit=True):
                    ns_code = st.text_input("Sensor Code", placeholder="e.g., IOT-AUX1")
                    ns_name = st.text_input("Sensor Name", placeholder="Aux Pressure/Flow Node")
                    ns_type = st.selectbox("Type", ["inlet", "building", "outlet"])
                    r_opts = {r["name"]: r["id"] for r in roads}
                    ns_road_lbl = st.selectbox("Road", list(r_opts.keys()))
                    ns_noise = st.number_input("Noise σ", 0.0, 3.0, 0.25, step=0.05)
                    if st.form_submit_button("➕ Register Sensor"):
                        try:
                            net_mgr.add_sensor(
                                sensor_code=ns_code,
                                name=ns_name,
                                sensor_type=ns_type,
                                road_id=r_opts[ns_road_lbl],
                                noise_std=ns_noise,
                            )
                            st.success(f"Registered sensor `{ns_code}`.")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

    # Tab 4: Maintenance Tickets
    with tab_tickets:
        tickets = repo.list_tickets()
        roads = repo.list_roads()
        if tickets:
            st.dataframe(
                pd.DataFrame(tickets)[
                    [
                        "ticket_code",
                        "road_name",
                        "title",
                        "priority",
                        "status",
                        "assigned_to",
                        "updated_at",
                    ]
                ].rename(columns={"road_name": "Road"}),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No maintenance tickets yet.")

        tc1, tc2 = st.columns(2)
        with tc1:
            st.subheader("Create Maintenance Ticket")
            with st.form("add_ticket_form", clear_on_submit=True):
                t_title = st.text_input("Title", placeholder="Valve leak check")
                t_desc = st.text_area("Description", placeholder="Details & location")
                r_opts = {"General / Network": None}
                for r in roads:
                    r_opts[r["name"]] = r["id"]
                t_road_lbl = st.selectbox("Road", list(r_opts.keys()))
                tc_a, tc_b = st.columns(2)
                with tc_a:
                    t_prio = st.selectbox("Priority", ["low", "medium", "high", "critical"], index=1)
                with tc_b:
                    t_owner = st.text_input("Assigned To", value="Field Unit 1")
                if st.form_submit_button("Create Ticket", type="primary"):
                    if not t_title.strip():
                        st.error("Ticket title is required.")
                    else:
                        repo.create_ticket(
                            title=t_title,
                            description=t_desc,
                            road_id=r_opts[t_road_lbl],
                            priority=t_prio,
                            assigned_to=t_owner,
                        )
                        st.success("Maintenance ticket created.")
                        st.rerun()

        with tc2:
            st.subheader("Update Ticket Status")
            if tickets:
                t_map = {f"{t['ticket_code']} — {t['title']}": t for t in tickets}
                t_lbl = st.selectbox("Select Ticket", list(t_map.keys()))
                t_sel = t_map[t_lbl]
                new_t_status = st.selectbox(
                    "Status",
                    ["open", "in_progress", "completed", "cancelled"],
                    index=["open", "in_progress", "completed", "cancelled"].index(t_sel["status"]),
                )
                new_t_owner = st.text_input("Assignee", value=t_sel["assigned_to"], key="upd_t_owner")
                new_t_notes = st.text_area(
                    "Resolution / Progress Notes",
                    value=t_sel.get("resolution_notes", ""),
                    key="upd_t_notes",
                )
                if st.button("Update Ticket", use_container_width=True):
                    repo.update_ticket(
                        t_sel["id"],
                        status=new_t_status,
                        assigned_to=new_t_owner,
                        resolution_notes=new_t_notes,
                    )
                    st.toast(f"Updated {t_sel['ticket_code']}", icon="🛠️")
                    st.rerun()

    # Tab 5: Detection Settings & Demo Reset
    with tab_settings:
        st.subheader("Mass Balance Thresholds & Parameters")
        settings = repo.get_settings()

        with st.form("settings_form"):
            s1, s2, s3 = st.columns(3)
            with s1:
                min_tol = st.number_input(
                    "Noise Tolerance (L/min)",
                    0.5,
                    20.0,
                    float(settings.get("min_loss_lpm_tolerance", 3.0)),
                    step=0.5,
                )
                minor_lpm = st.number_input(
                    "Minor Leak (L/min)",
                    1.0,
                    30.0,
                    float(settings.get("minor_loss_lpm", 3.5)),
                    step=0.5,
                )
                minor_pct = st.number_input(
                    "Minor Leak (%)",
                    0.5,
                    25.0,
                    float(settings.get("minor_loss_pct", 2.5)),
                    step=0.5,
                )
            with s2:
                mod_lpm = st.number_input(
                    "Moderate Leak (L/min)",
                    5.0,
                    60.0,
                    float(settings.get("moderate_loss_lpm", 14.0)),
                    step=0.5,
                )
                mod_pct = st.number_input(
                    "Moderate Leak (%)",
                    2.0,
                    40.0,
                    float(settings.get("moderate_loss_pct", 8.0)),
                    step=0.5,
                )
                water_cost = st.number_input(
                    "Water Cost ($ per 1,000 L)",
                    0.1,
                    20.0,
                    float(settings.get("water_cost_per_kl", 1.80)),
                    step=0.1,
                )
            with s3:
                crit_lpm = st.number_input(
                    "Critical Leak (L/min)",
                    10.0,
                    100.0,
                    float(settings.get("critical_loss_lpm", 28.0)),
                    step=1.0,
                )
                crit_pct = st.number_input(
                    "Critical Leak (%)",
                    5.0,
                    60.0,
                    float(settings.get("critical_loss_pct", 15.0)),
                    step=0.5,
                )
                outlet_r = st.number_input(
                    "Default Outlet Ratio",
                    0.05,
                    0.50,
                    float(settings.get("outlet_ratio", 0.22)),
                    step=0.01,
                )
            if st.form_submit_button("💾 Save Threshold Settings", type="primary"):
                repo.set_settings_bulk(
                    {
                        "min_loss_lpm_tolerance": min_tol,
                        "minor_loss_lpm": minor_lpm,
                        "minor_loss_pct": minor_pct,
                        "moderate_loss_lpm": mod_lpm,
                        "moderate_loss_pct": mod_pct,
                        "critical_loss_lpm": crit_lpm,
                        "critical_loss_pct": crit_pct,
                        "water_cost_per_kl": water_cost,
                        "outlet_ratio": outlet_r,
                    }
                )
                st.success("Detection thresholds updated immediately.")

        st.markdown("<div class='hx-divider'></div>", unsafe_allow_html=True)
        st.subheader("Database Reset")
        st.caption(
            "Reset SQLite database back to Main Avenue, Park Street, Lakeview Road (15 buildings, 21 virtual sensors, and 48h demo history)."
        )
        confirm = st.checkbox("I understand this will overwrite current database records.")
        if st.button("🔄 Reset & Re-Seed Demo Data", disabled=not confirm):
            res = seed_database(force_reset=True)
            st.success(
                f"Database reset: {res['roads']} roads, {res['buildings']} buildings, {res['sensors']} sensors."
            )
            st.rerun()
