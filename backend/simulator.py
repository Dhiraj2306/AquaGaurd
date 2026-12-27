"""Virtual flow sensor simulator for Hydronex.

Supports diurnal water demand modeling, Gaussian noise, calibration offsets,
multi-road leak injection, sensor faults, and manual overrides.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from backend.network_model import NetworkTopology


@dataclass
class SimulationBatch:
    """Generated sensor reading batch ready for detection and persistence."""

    readings_by_code: dict[str, float]
    readings_by_id: list[tuple[int, float]]
    source: str
    is_injected_leak: bool
    hour: int
    metadata: dict[str, Any]


def diurnal_multiplier(hour: int) -> float:
    """Compute realistic municipal demand factor for an hour (0-23)."""
    h = hour % 24
    morning_peak = 0.42 * math.exp(-((h - 8) ** 2) / 6.0)
    evening_peak = 0.36 * math.exp(-((h - 19) ** 2) / 7.5)
    night_drop = -0.35 * math.exp(-((h - 3) ** 2) / 6.0)
    return max(0.45, 0.92 + morning_peak + evening_peak + night_drop)


class SensorSimulator:
    """Generates flow readings across any dynamic NetworkTopology."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)

    def simulate(
        self,
        topology: NetworkTopology,
        hour: int | None = None,
        noise_scale: float = 1.0,
        outlet_ratio: float = 0.22,
        injected_leaks: dict[str, float] | None = None,
        fault_sensors: list[str] | None = None,
        use_diurnal: bool = True,
    ) -> SimulationBatch:
        """Generate a synchronized batch of readings for all sensors in topology.

        Args:
            topology: Current network topology.
            hour: Hour of day (0-23) for diurnal scaling. Defaults to current hour.
            noise_scale: Multiplier for sensor Gaussian noise (0.0 for deterministic).
            outlet_ratio: Ratio of road building demand exiting the end-outlet.
            injected_leaks: Mapping `{road_code: leak_lpm}`. Positive values add
                water loss (inlet > consumed + outlet); negative values simulate
                negative imbalance / drift.
            fault_sensors: Optional list of sensor_codes experiencing fault drift.
            use_diurnal: Whether to apply diurnal demand variation.
        """
        eff_hour = datetime.now().hour if hour is None else int(hour) % 24
        mult = diurnal_multiplier(eff_hour) if use_diurnal else 1.0
        leaks_norm = {k.upper(): float(v) for k, v in (injected_leaks or {}).items()}
        faults_norm = {s.upper() for s in (fault_sensors or [])}

        readings_by_code: dict[str, float] = {}
        readings_by_id: list[tuple[int, float]] = []
        any_leak = any(abs(v) > 0.01 for v in leaks_norm.values())

        for road in topology.roads:
            r_code = road.code.upper()
            leak_lpm = leaks_norm.get(r_code, 0.0)
            road_active = road.status != "inactive"

            consumed = 0.0
            for building in road.buildings:
                sensor = building.sensor
                if not road_active or building.status != "active":
                    flow = 0.0
                else:
                    base = building.base_demand_lpm * mult
                    std = (sensor.noise_std if sensor else 0.25) * max(0.0, noise_scale)
                    offset = sensor.calibration_offset if sensor else 0.0
                    flow = max(0.0, base + self.rng.gauss(0.0, std) + offset)
                    if sensor and (sensor.status == "fault" or sensor.sensor_code.upper() in faults_norm):
                        flow = max(0.0, flow * 1.35 + 4.0)
                flow = round(flow, 2)
                consumed += flow
                if sensor:
                    readings_by_code[sensor.sensor_code] = flow
                    readings_by_id.append((sensor.id, flow))

            # End-outlet flow
            n_out = len(road.outlet_sensors)
            total_outlet = 0.0
            if n_out > 0:
                outlet_base_total = (consumed * max(0.05, outlet_ratio)) if road_active else 0.0
                per_out = outlet_base_total / n_out
                for s in road.outlet_sensors:
                    std = s.noise_std * max(0.0, noise_scale)
                    val = max(0.0, per_out + self.rng.gauss(0.0, std) + s.calibration_offset)
                    if s.status == "fault" or s.sensor_code.upper() in faults_norm:
                        val = max(0.0, val * 1.4 + 3.0)
                    val = round(val, 2)
                    total_outlet += val
                    readings_by_code[s.sensor_code] = val
                    readings_by_id.append((s.id, val))

            # Inlet flow balances consumed + outlet + injected leak (+ small noise)
            n_in = len(road.inlet_sensors)
            if n_in > 0:
                inlet_base_total = (consumed + total_outlet + leak_lpm) if road_active else 0.0
                per_in = inlet_base_total / n_in
                for s in road.inlet_sensors:
                    std = s.noise_std * max(0.0, noise_scale)
                    val = max(0.0, per_in + self.rng.gauss(0.0, std) + s.calibration_offset)
                    if s.status == "fault" or s.sensor_code.upper() in faults_norm:
                        # Faulty inlet under-reports only when no explicit negative leak set
                        if leak_lpm >= 0:
                            val = max(0.0, val * 0.85)
                    val = round(val, 2)
                    readings_by_code[s.sensor_code] = val
                    readings_by_id.append((s.id, val))

            # Extra custom sensors attached to road
            for s in road.extra_sensors:
                val = round(max(0.0, 5.0 * mult + self.rng.gauss(0.0, s.noise_std * max(0.0, noise_scale))), 2)
                readings_by_code[s.sensor_code] = val
                readings_by_id.append((s.id, val))

        source = "leak_sim" if any_leak else "auto"
        return SimulationBatch(
            readings_by_code=readings_by_code,
            readings_by_id=readings_by_id,
            source=source,
            is_injected_leak=any_leak,
            hour=eff_hour,
            metadata={
                "diurnal_multiplier": round(mult, 3),
                "noise_scale": noise_scale,
                "outlet_ratio": outlet_ratio,
                "injected_leaks": leaks_norm,
                "fault_sensors": sorted(faults_norm),
            },
        )

    def build_manual_batch(
        self,
        topology: NetworkTopology,
        manual_readings: dict[str, float],
        is_injected_leak: bool = False,
    ) -> SimulationBatch:
        """Normalize user-entered manual sensor values into a SimulationBatch."""
        readings_by_code: dict[str, float] = {}
        readings_by_id: list[tuple[int, float]] = []

        for sensor in topology.all_sensors:
            val = max(0.0, float(manual_readings.get(sensor.sensor_code, 0.0)))
            val = round(val, 2)
            readings_by_code[sensor.sensor_code] = val
            readings_by_id.append((sensor.id, val))

        return SimulationBatch(
            readings_by_code=readings_by_code,
            readings_by_id=readings_by_id,
            source="manual",
            is_injected_leak=is_injected_leak,
            hour=datetime.now().hour,
            metadata={"manual_override": True},
        )

