"""Continuous monitoring orchestrator for Hydronex.

Coordinates topology loading, sensor simulation (or manual input),
mass balance leakage detection, database persistence, and alert dispatch.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from backend.alert_manager import AlertManager
from backend.config import DetectionThresholds
from backend.leakage_detector import LeakageDetector
from backend.network_model import NetworkTopology, SystemBalanceResult
from backend.simulator import SensorSimulator, SimulationBatch
from database.repository import HydronexRepository


class MonitoringService:
    """High-level runtime orchestrator for Hydronex monitoring cycles."""

    def __init__(self, repo: HydronexRepository) -> None:
        self.repo = repo
        self.simulator = SensorSimulator()
        self.alert_manager = AlertManager(repo)

    def get_thresholds(self) -> DetectionThresholds:
        return DetectionThresholds.from_settings(self.repo.get_settings())

    def get_outlet_ratio(self) -> float:
        try:
            return float(self.repo.get_settings().get("outlet_ratio", 0.22))
        except (TypeError, ValueError):
            return 0.22

    def get_default_noise_std(self) -> float:
        try:
            return float(self.repo.get_settings().get("default_noise_std", 0.35))
        except (TypeError, ValueError):
            return 0.35

    def _build_detector(self) -> LeakageDetector:
        return LeakageDetector(thresholds=self.get_thresholds())

    def _persist_and_detect(
        self,
        topology: NetworkTopology,
        batch: SimulationBatch,
        timestamp: str | None = None,
        create_alerts: bool = True,
    ) -> dict[str, Any]:
        ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        batch_id = f"MON-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"

        self.repo.insert_readings_batch(
            batch_id=batch_id,
            timestamp=ts,
            readings=batch.readings_by_id,
            source=batch.source,
            is_injected_leak=batch.is_injected_leak,
        )

        detector = self._build_detector()
        balance = detector.analyze_network(
            topology=topology,
            readings_by_code=batch.readings_by_code,
            batch_id=batch_id,
            timestamp=ts,
        )

        created_alerts: list[int] = []
        created_events: list[int] = []

        for r in balance.road_results:
            if r.severity != "normal":
                event_id = self.repo.insert_leak_event(
                    batch_id=batch_id,
                    timestamp=ts,
                    road_id=r.road_id,
                    severity=r.severity,
                    inlet_flow_lpm=r.inlet_flow_lpm,
                    consumed_flow_lpm=r.consumed_flow_lpm,
                    outlet_flow_lpm=r.outlet_flow_lpm,
                    loss_lpm=r.imbalance_lpm,
                    loss_pct=r.loss_pct,
                    confidence=r.confidence,
                    status="active",
                    suspected_zone=r.suspected_zone,
                    description=r.description,
                )
                created_events.append(event_id)
                if create_alerts:
                    alert_id = self.alert_manager.process_road_result(
                        result=r, leak_event_id=event_id, timestamp=ts
                    )
                    if alert_id is not None:
                        created_alerts.append(alert_id)

        return {
            "batch_id": batch_id,
            "timestamp": ts,
            "source": batch.source,
            "readings_by_code": batch.readings_by_code,
            "balance": balance,
            "created_event_ids": created_events,
            "created_alert_ids": created_alerts,
            "metadata": batch.metadata,
        }

    def run_auto_cycle(
        self,
        hour: int | None = None,
        noise_scale: float = 1.0,
        outlet_ratio: float | None = None,
        injected_leaks: dict[str, float] | None = None,
        fault_sensors: list[str] | None = None,
        use_diurnal: bool = True,
        create_alerts: bool = True,
    ) -> dict[str, Any]:
        """Simulate one full network tick, run detection, store results & raise alerts."""
        topology = NetworkTopology.from_repository(self.repo)
        ratio = self.get_outlet_ratio() if outlet_ratio is None else outlet_ratio
        batch = self.simulator.simulate(
            topology=topology,
            hour=hour,
            noise_scale=noise_scale,
            outlet_ratio=ratio,
            injected_leaks=injected_leaks,
            fault_sensors=fault_sensors,
            use_diurnal=use_diurnal,
        )
        return self._persist_and_detect(
            topology=topology, batch=batch, create_alerts=create_alerts
        )

    def run_manual_cycle(
        self,
        manual_readings: dict[str, float],
        is_injected_leak: bool = False,
        create_alerts: bool = True,
    ) -> dict[str, Any]:
        """Evaluate user-supplied manual sensor readings through the detector."""
        topology = NetworkTopology.from_repository(self.repo)
        batch = self.simulator.build_manual_batch(
            topology=topology,
            manual_readings=manual_readings,
            is_injected_leak=is_injected_leak,
        )
        return self._persist_and_detect(
            topology=topology, batch=batch, create_alerts=create_alerts
        )

    def preview_manual_balance(
        self, manual_readings: dict[str, float]
    ) -> SystemBalanceResult:
        """Compute live mass balance preview without writing to the database."""
        topology = NetworkTopology.from_repository(self.repo)
        detector = self._build_detector()
        return detector.analyze_network(
            topology=topology,
            readings_by_code=manual_readings,
            batch_id="PREVIEW",
        )

    def get_latest_snapshot(self) -> dict[str, Any]:
        """Return latest persisted readings alongside freshly evaluated mass balance."""
        topology = NetworkTopology.from_repository(self.repo)
        batch_id = self.repo.get_latest_batch_id()
        if not batch_id:
            return {
                "batch_id": None,
                "timestamp": None,
                "topology": topology,
                "readings_by_code": {},
                "balance": None,
                "counts": self.repo.get_counts(),
            }

        rows = self.repo.get_readings_for_batch(batch_id)
        readings_by_code = {r["sensor_code"]: float(r["flow_rate_lpm"]) for r in rows}
        ts = rows[0]["timestamp"] if rows else None
        detector = self._build_detector()
        balance = detector.analyze_network(
            topology=topology,
            readings_by_code=readings_by_code,
            batch_id=batch_id,
            timestamp=ts,
        )
        return {
            "batch_id": batch_id,
            "timestamp": ts,
            "topology": topology,
            "readings_by_code": readings_by_code,
            "raw_readings": rows,
            "balance": balance,
            "counts": self.repo.get_counts(),
        }

