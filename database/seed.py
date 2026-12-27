"""Idempotent seed script for Hydronex.

Creates the initial 3 roads, 15 buildings, and 21 virtual flow sensors
plus 48 hours of realistic historical telemetry, sample leak events,
alerts, and maintenance tickets.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from database.db import init_db, resolve_db_path
from database.repository import HydronexRepository

DEFAULT_SETTINGS: dict[str, str] = {
    "min_loss_lpm_tolerance": "3.0",
    "minor_loss_pct": "2.5",
    "moderate_loss_pct": "8.0",
    "critical_loss_pct": "15.0",
    "minor_loss_lpm": "3.5",
    "moderate_loss_lpm": "14.0",
    "critical_loss_lpm": "28.0",
    "anomaly_negative_lpm": "-3.5",
    "anomaly_negative_pct": "-2.5",
    "water_cost_per_kl": "1.80",
    "default_noise_std": "0.35",
    "auto_refresh_seconds": "5",
    "outlet_ratio": "0.22",
}

INITIAL_ROADS: list[dict[str, Any]] = [
    {
        "code": "R1",
        "name": "Main Avenue",
        "description": "Primary commercial and mixed-use distribution trunk",
        "length_m": 620.0,
        "diameter_mm": 250.0,
        "material": "DI",
        "x_order": 1,
        "buildings": [
            ("R1-B1", "Apex Plaza", "commercial", 16.5, 110),
            ("R1-B2", "Metro Residency", "residential", 14.0, 68),
            ("R1-B3", "City Care Clinic", "hospital", 20.0, 95),
            ("R1-B4", "Civic Library", "institutional", 10.5, 55),
            ("R1-B5", "Harbor Bistro Block", "commercial", 15.0, 72),
        ],
    },
    {
        "code": "R2",
        "name": "Park Street",
        "description": "Greenbelt residential corridor with school campus",
        "length_m": 540.0,
        "diameter_mm": 200.0,
        "material": "HDPE",
        "x_order": 2,
        "buildings": [
            ("R2-B1", "Willow Apartments", "residential", 13.5, 60),
            ("R2-B2", "Oakwood School", "school", 18.0, 240),
            ("R2-B3", "Sunrise Villas", "residential", 12.0, 44),
            ("R2-B4", "Parkview Market", "commercial", 13.0, 65),
            ("R2-B5", "Cedar Court", "residential", 11.5, 48),
        ],
    },
    {
        "code": "R3",
        "name": "Lakeview Road",
        "description": "Outer waterfront feeder line serving residential & hospitality units",
        "length_m": 710.0,
        "diameter_mm": 200.0,
        "material": "PVC",
        "x_order": 3,
        "buildings": [
            ("R3-B1", "Lakeview Heights", "residential", 14.5, 66),
            ("R3-B2", "Bluewater Hotel", "commercial", 22.0, 120),
            ("R3-B3", "Marina Commons", "commercial", 15.5, 80),
            ("R3-B4", "Lotus Gardens", "residential", 11.0, 42),
            ("R3-B5", "Community Sports Hall", "institutional", 12.5, 90),
        ],
    },
]


def _diurnal_multiplier(hour: int) -> float:
    """Smooth realistic municipal water demand curve by hour of day."""
    morning_peak = 0.42 * math.exp(-((hour - 8) ** 2) / 6.0)
    evening_peak = 0.36 * math.exp(-((hour - 19) ** 2) / 7.5)
    night_drop = -0.35 * math.exp(-((hour - 3) ** 2) / 6.0)
    return max(0.45, 0.92 + morning_peak + evening_peak + night_drop)


def _classify_seed_loss(loss_lpm: float, loss_pct: float) -> str:
    if loss_lpm >= 28.0 or loss_pct >= 15.0:
        return "critical"
    if loss_lpm >= 14.0 or loss_pct >= 8.0:
        return "moderate"
    if loss_lpm >= 3.5 and loss_pct >= 2.5:
        return "minor"
    return "normal"


def seed_database(
    db_path: str | Path | None = None,
    force_reset: bool = False,
    history_hours: int = 48,
    random_seed: int = 42,
) -> dict[str, Any]:
    """Seed the Hydronex database with the initial network and telemetry."""
    path = resolve_db_path(db_path)
    init_db(path)
    repo = HydronexRepository(path)

    counts = repo.get_counts()
    if not force_reset and counts["roads"] > 0:
        return {"seeded": False, **counts}

    if force_reset:
        repo.clear_all_data()

    rng = random.Random(random_seed)
    repo.set_settings_bulk(DEFAULT_SETTINGS)

    road_map: dict[str, dict[str, Any]] = {}

    for road_spec in INITIAL_ROADS:
        road_id = repo.create_road(
            code=road_spec["code"],
            name=road_spec["name"],
            description=road_spec["description"],
            length_m=road_spec["length_m"],
            diameter_mm=road_spec["diameter_mm"],
            material=road_spec["material"],
            status="active",
            x_order=road_spec["x_order"],
        )
        inlet_sensor_id = repo.create_sensor(
            sensor_code=f"S-{road_spec['code']}-IN",
            name=f"{road_spec['name']} Inlet Meter",
            sensor_type="inlet",
            road_id=road_id,
            building_id=None,
            noise_std=0.35,
        )
        building_entries: list[dict[str, Any]] = []
        for idx, (b_code, b_name, b_type, base_demand, occupants) in enumerate(
            road_spec["buildings"], start=1
        ):
            b_id = repo.create_building(
                road_id=road_id,
                code=b_code,
                name=b_name,
                building_type=b_type,
                base_demand_lpm=base_demand,
                occupants=occupants,
                sequence_order=idx,
            )
            s_id = repo.create_sensor(
                sensor_code=f"S-{b_code}",
                name=f"{b_name} Supply Meter",
                sensor_type="building",
                road_id=road_id,
                building_id=b_id,
                noise_std=0.25,
            )
            building_entries.append(
                {"id": b_id, "sensor_id": s_id, "base_demand": base_demand}
            )
        outlet_sensor_id = repo.create_sensor(
            sensor_code=f"S-{road_spec['code']}-OUT",
            name=f"{road_spec['name']} End-Outlet Meter",
            sensor_type="outlet",
            road_id=road_id,
            building_id=None,
            noise_std=0.30,
        )
        road_map[road_spec["code"]] = {
            "id": road_id,
            "name": road_spec["name"],
            "inlet_sensor_id": inlet_sensor_id,
            "outlet_sensor_id": outlet_sensor_id,
            "buildings": building_entries,
        }

    # Generate historical hourly telemetry batches ending "now"
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    start_time = now - timedelta(hours=history_hours - 1)
    outlet_ratio = float(DEFAULT_SETTINGS["outlet_ratio"])

    last_r2_leak_event_id: int | None = None
    last_r2_leak_ts: str | None = None
    resolved_r1_event_id: int | None = None
    resolved_r1_ts: str | None = None

    for step in range(history_hours):
        ts_dt = start_time + timedelta(hours=step)
        ts_str = ts_dt.strftime("%Y-%m-%d %H:%M:%S")
        batch_id = f"SEED-{ts_dt.strftime('%Y%m%d%H%M%S')}"
        mult = _diurnal_multiplier(ts_dt.hour)

        batch_readings: list[tuple[int, float]] = []
        any_injected = False

        for r_code, r_info in road_map.items():
            # Historical resolved moderate leak on R1 (hours 14..18)
            injected_leak = 0.0
            if r_code == "R1" and 14 <= step <= 18:
                injected_leak = 18.5 + rng.uniform(-1.5, 1.5)
            # Recent active minor/moderate leak on R2 (last 4 hours)
            elif r_code == "R2" and step >= history_hours - 4:
                injected_leak = 15.8 + rng.uniform(-1.2, 1.4)

            if injected_leak > 0:
                any_injected = True

            b_flows: list[float] = []
            for b in r_info["buildings"]:
                flow = max(1.0, b["base_demand"] * mult + rng.gauss(0, 0.45))
                b_flows.append(flow)
                batch_readings.append((b["sensor_id"], round(flow, 2)))

            consumed = sum(b_flows)
            outlet = max(2.0, consumed * outlet_ratio + rng.gauss(0, 0.35))
            inlet = max(0.0, consumed + outlet + injected_leak + rng.gauss(0, 0.45))

            batch_readings.append((r_info["inlet_sensor_id"], round(inlet, 2)))
            batch_readings.append((r_info["outlet_sensor_id"], round(outlet, 2)))

            loss = inlet - (consumed + outlet)
            loss_pct = (loss / inlet * 100.0) if inlet > 0 else 0.0
            severity = _classify_seed_loss(loss, loss_pct)

            if severity != "normal":
                event_status = "resolved" if r_code == "R1" else "active"
                confidence = min(0.99, max(0.65, abs(loss) / 25.0))
                ev_id = repo.insert_leak_event(
                    batch_id=batch_id,
                    timestamp=ts_str,
                    road_id=r_info["id"],
                    severity=severity,
                    inlet_flow_lpm=inlet,
                    consumed_flow_lpm=consumed,
                    outlet_flow_lpm=outlet,
                    loss_lpm=loss,
                    loss_pct=loss_pct,
                    confidence=confidence,
                    status=event_status,
                    suspected_zone=f"{r_info['name']} main distribution line",
                    description=(
                        f"Detected {severity} water balance deviation of "
                        f"{loss:.2f} L/min ({loss_pct:.1f}%) on {r_info['name']}."
                    ),
                )
                if r_code == "R1":
                    resolved_r1_event_id = ev_id
                    resolved_r1_ts = ts_str
                elif r_code == "R2":
                    last_r2_leak_event_id = ev_id
                    last_r2_leak_ts = ts_str

        repo.insert_readings_batch(
            batch_id=batch_id,
            timestamp=ts_str,
            readings=batch_readings,
            source="seed",
            is_injected_leak=any_injected,
        )

    # Create sample alerts & maintenance tickets for immediate richness
    if resolved_r1_event_id and resolved_r1_ts:
        r1_alert_id = repo.create_alert(
            road_id=road_map["R1"]["id"],
            severity="moderate",
            title="Moderate Leak Resolved — Main Avenue",
            message=(
                "Historical joint seepage near City Care Clinic caused ~18.5 L/min loss. "
                "Field crew repaired gasket and verified normal balance."
            ),
            leak_event_id=resolved_r1_event_id,
            timestamp=resolved_r1_ts,
            status="resolved",
        )
        t_id = repo.create_ticket(
            title="Replace flanged joint gasket on Main Avenue",
            description="Investigated and replaced leaking flanged gasket near City Care Clinic branch tee.",
            road_id=road_map["R1"]["id"],
            leak_event_id=resolved_r1_event_id,
            alert_id=r1_alert_id,
            priority="high",
            status="open",
            assigned_to="Team Alpha",
        )
        repo.update_ticket(
            t_id,
            status="completed",
            resolution_notes="Gasket replaced; post-repair mass balance variance dropped below 0.8%.",
        )

    if last_r2_leak_event_id and last_r2_leak_ts:
        r2_alert_id = repo.create_alert(
            road_id=road_map["R2"]["id"],
            severity="moderate",
            title="Active Moderate Leak — Park Street",
            message=(
                "Sustained imbalance (~15.8 L/min) detected between Park Street inlet and "
                "combined building/outlet meters. Inspection recommended."
            ),
            leak_event_id=last_r2_leak_event_id,
            timestamp=last_r2_leak_ts,
            status="open",
        )
        repo.create_ticket(
            title="Acoustic inspection on Park Street",
            description="Suspected subsurface service-line leak along Park Street segment near Oakwood School.",
            road_id=road_map["R2"]["id"],
            leak_event_id=last_r2_leak_event_id,
            alert_id=r2_alert_id,
            priority="high",
            status="in_progress",
            assigned_to="Field Unit 2",
        )

    final_counts = repo.get_counts()
    return {"seeded": True, **final_counts}


def ensure_seeded(db_path: str | Path | None = None) -> dict[str, Any]:
    """Ensure the database schema exists and initial data is seeded once."""
    return seed_database(db_path=db_path, force_reset=False)


if __name__ == "__main__":
    summary = seed_database(force_reset=False)
    print(f"Hydronex seed summary: {summary}")

