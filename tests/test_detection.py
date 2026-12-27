"""Mass balance leakage detection algorithm tests for Hydronex."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.config import DetectionThresholds
from backend.leakage_detector import LeakageDetector
from backend.monitoring import MonitoringService
from backend.network_manager import NetworkManager
from backend.network_model import NetworkTopology
from backend.simulator import SensorSimulator
from database.repository import HydronexRepository
from database.seed import seed_database


class TestLeakageDetection(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_detect.db"
        seed_database(db_path=self.db_path, history_hours=2)
        self.repo = HydronexRepository(self.db_path)
        self.topo = NetworkTopology.from_repository(self.repo)
        self.sim = SensorSimulator(seed=7)
        self.detector = LeakageDetector(DetectionThresholds())

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_balanced_network_reports_normal(self) -> None:
        batch = self.sim.simulate(self.topo, hour=9, noise_scale=0.0)
        result = self.detector.analyze_network(self.topo, batch.readings_by_code)
        self.assertEqual(result.worst_severity, "normal")
        self.assertEqual(result.active_leak_count, 0)
        self.assertEqual(result.suspected_roads, [])

    def test_severity_classification_levels(self) -> None:
        self.assertEqual(self.detector.classify_imbalance(1.2, 1.0), "normal")
        self.assertEqual(self.detector.classify_imbalance(6.0, 5.5), "minor")
        self.assertEqual(self.detector.classify_imbalance(18.0, 11.0), "moderate")
        self.assertEqual(self.detector.classify_imbalance(35.0, 22.0), "critical")
        self.assertEqual(self.detector.classify_imbalance(-10.0, -9.0), "sensor_anomaly")

    def test_multi_road_leak_identification(self) -> None:
        batch = self.sim.simulate(
            self.topo,
            hour=14,
            noise_scale=0.0,
            injected_leaks={"R1": 11.0, "R3": 36.0},
        )
        result = self.detector.analyze_network(self.topo, batch.readings_by_code)
        by_code = {r.road_code: r for r in result.road_results}

        self.assertEqual(by_code["R1"].severity, "moderate")
        self.assertEqual(by_code["R2"].severity, "normal")
        self.assertEqual(by_code["R3"].severity, "critical")
        self.assertEqual(result.worst_severity, "critical")
        self.assertCountEqual(result.suspected_roads, ["R1", "R3"])

    def test_detection_works_automatically_on_newly_added_road(self) -> None:
        mgr = NetworkManager(self.repo)
        mgr.add_road(name="Dynamic Expansion Way", initial_buildings=3)
        expanded_topo = mgr.get_topology()
        self.assertEqual(len(expanded_topo.roads), 4)

        batch = self.sim.simulate(
            expanded_topo,
            hour=11,
            noise_scale=0.0,
            injected_leaks={"R4": 24.0},
        )
        result = self.detector.analyze_network(expanded_topo, batch.readings_by_code)
        by_code = {r.road_code: r for r in result.road_results}

        self.assertIn("R4", by_code)
        self.assertTrue(by_code["R4"].is_leak)
        self.assertAlmostEqual(by_code["R4"].imbalance_lpm, 24.0, places=1)
        self.assertEqual(by_code["R1"].severity, "normal")

    def test_monitoring_service_end_to_end_and_alert_dedup(self) -> None:
        monitoring = MonitoringService(self.repo)
        # First tick with critical leak on R3
        monitoring.run_auto_cycle(
            noise_scale=0.0, injected_leaks={"R3": 35.0}, create_alerts=True
        )
        r3 = self.repo.get_road_by_code("R3")
        assert r3 is not None
        r3_alerts_1 = [
            a for a in self.repo.list_alerts(road_id=r3["id"]) if a["status"] != "resolved"
        ]
        self.assertEqual(len(r3_alerts_1), 1)
        self.assertEqual(r3_alerts_1[0]["severity"], "critical")

        # Second tick on same road should update/deduplicate instead of flooding
        monitoring.run_auto_cycle(
            noise_scale=0.0, injected_leaks={"R3": 32.0}, create_alerts=True
        )
        r3_alerts_2 = [
            a for a in self.repo.list_alerts(road_id=r3["id"]) if a["status"] != "resolved"
        ]
        self.assertEqual(len(r3_alerts_2), 1)


if __name__ == "__main__":
    unittest.main()
