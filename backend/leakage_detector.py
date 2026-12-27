"""Topology-agnostic mass balance leakage detection engine for Hydronex.

Computes per-road and system-wide water balance:
    Imbalance = Inlet - (Sum(Building Supplies) + End Outlet)

Adding roads, buildings, or sensors to the network requires zero modifications
to this algorithm.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from backend.config import DetectionThresholds, SEVERITY_ORDER
from backend.network_model import (
    NetworkTopology,
    RoadBalanceResult,
    RoadNode,
    SystemBalanceResult,
)


class LeakageDetector:
    """Performs mass balance analysis and classifies leak severities."""

    def __init__(self, thresholds: DetectionThresholds | None = None) -> None:
        self.thresholds = thresholds or DetectionThresholds()

    def classify_imbalance(self, imbalance_lpm: float, loss_pct: float) -> str:
        """Classify road water balance deviation into a severity level."""
        t = self.thresholds

        # Negative imbalance: reported outflow exceeds inlet (possible sensor fault/drift)
        if imbalance_lpm <= t.anomaly_negative_lpm and loss_pct <= t.anomaly_negative_pct:
            return "sensor_anomaly"

        # Within normal noise tolerance
        if imbalance_lpm <= t.min_loss_lpm_tolerance:
            return "normal"

        # Positive imbalance: water loss detection
        if imbalance_lpm >= t.critical_loss_lpm or loss_pct >= t.critical_loss_pct:
            return "critical"
        if imbalance_lpm >= t.moderate_loss_lpm or loss_pct >= t.moderate_loss_pct:
            return "moderate"
        if imbalance_lpm >= t.minor_loss_lpm or loss_pct >= t.minor_loss_pct:
            return "minor"
        return "normal"

    def estimate_confidence(
        self, imbalance_lpm: float, severity: str, has_fault_sensor: bool
    ) -> float:
        """Estimate detection confidence in [0.0, 0.99] based on signal-to-noise ratio."""
        if severity == "normal":
            return 0.95
        tol = max(0.5, self.thresholds.min_loss_lpm_tolerance)
        snr = abs(imbalance_lpm) / tol
        base = min(0.99, max(0.55, 0.45 + 0.14 * snr))
        if has_fault_sensor and severity != "sensor_anomaly":
            base = max(0.45, base - 0.18)
        return round(base, 3)

    def analyze_road(
        self, road: RoadNode, readings_by_code: dict[str, float]
    ) -> RoadBalanceResult:
        """Run mass balance calculation for a single RoadNode."""
        inlet = sum(
            float(readings_by_code.get(s.sensor_code, 0.0)) for s in road.inlet_sensors
        )
        outlet = sum(
            float(readings_by_code.get(s.sensor_code, 0.0)) for s in road.outlet_sensors
        )

        building_flows: dict[str, float] = {}
        consumed = 0.0
        for b in road.buildings:
            if b.sensor:
                val = float(readings_by_code.get(b.sensor.sensor_code, 0.0))
            else:
                val = 0.0
            building_flows[b.code] = round(val, 2)
            consumed += val

        fault_sensors = [
            s.sensor_code for s in road.all_sensors if s.status == "fault"
        ]

        imbalance = inlet - (consumed + outlet)
        loss_pct = (imbalance / inlet * 100.0) if inlet > 0 else (
            -100.0 if (consumed + outlet) > self.thresholds.min_loss_lpm_tolerance else 0.0
        )

        severity = self.classify_imbalance(imbalance, loss_pct)
        confidence = self.estimate_confidence(imbalance, severity, bool(fault_sensors))
        daily_loss = max(0.0, imbalance) * 1440.0 if severity != "normal" else 0.0

        if severity == "normal":
            suspected_zone = "No anomaly"
            description = (
                f"{road.name} is balanced within tolerance "
                f"(Δ = {imbalance:+.2f} L/min, {loss_pct:+.1f}%)."
            )
        elif severity == "sensor_anomaly":
            suspected_zone = f"{road.name} inlet/branch metering"
            description = (
                f"Negative balance of {imbalance:.2f} L/min ({loss_pct:.1f}%) on {road.name}. "
                f"Reported outflow exceeds inlet — inspect sensor calibration or backflow."
            )
        else:
            b_names = ", ".join(b.name for b in road.buildings) or "main line"
            suspected_zone = f"{road.name} main line ({b_names})"
            description = (
                f"Detected {severity} leak on {road.name}: "
                f"{imbalance:.2f} L/min lost ({loss_pct:.1f}% of inlet), "
                f"projected {daily_loss:,.0f} L/day."
            )

        return RoadBalanceResult(
            road_id=road.id,
            road_code=road.code,
            road_name=road.name,
            inlet_flow_lpm=inlet,
            consumed_flow_lpm=consumed,
            outlet_flow_lpm=outlet,
            imbalance_lpm=imbalance,
            loss_pct=loss_pct,
            severity=severity,
            confidence=confidence,
            daily_projected_loss_l=daily_loss,
            suspected_zone=suspected_zone,
            description=description,
            building_flows=building_flows,
            fault_sensors=fault_sensors,
        )

    def analyze_network(
        self,
        topology: NetworkTopology,
        readings_by_code: dict[str, float],
        batch_id: str = "",
        timestamp: str | None = None,
    ) -> SystemBalanceResult:
        """Analyze every road in the topology and aggregate system-wide balance."""
        ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        road_results: list[RoadBalanceResult] = [
            self.analyze_road(road, readings_by_code) for road in topology.roads
        ]

        total_inlet = sum(r.inlet_flow_lpm for r in road_results)
        total_consumed = sum(r.consumed_flow_lpm for r in road_results)
        total_outlet = sum(r.outlet_flow_lpm for r in road_results)
        total_imbalance = total_inlet - (total_consumed + total_outlet)
        system_loss_pct = (
            (total_imbalance / total_inlet * 100.0) if total_inlet > 0 else 0.0
        )

        worst_severity = "normal"
        suspected_roads: list[str] = []
        for r in road_results:
            if SEVERITY_ORDER.get(r.severity, 0) > SEVERITY_ORDER.get(worst_severity, 0):
                worst_severity = r.severity
            if r.severity != "normal":
                suspected_roads.append(r.road_code)

        return SystemBalanceResult(
            batch_id=batch_id,
            timestamp=ts,
            total_inlet_lpm=total_inlet,
            total_consumed_lpm=total_consumed,
            total_outlet_lpm=total_outlet,
            total_imbalance_lpm=total_imbalance,
            system_loss_pct=system_loss_pct,
            worst_severity=worst_severity,
            suspected_roads=suspected_roads,
            road_results=road_results,
        )

    def update_thresholds(self, thresholds: DetectionThresholds) -> None:
        self.thresholds = thresholds

    @staticmethod
    def summarize_for_ui(result: SystemBalanceResult) -> dict[str, Any]:
        return result.to_dict()

