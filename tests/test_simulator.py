"""Virtual sensor simulator tests for Hydronex."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.network_model import NetworkTopology
from backend.simulator import SensorSimulator, diurnal_multiplier
from database.repository import HydronexRepository
from database.seed import seed_database


class TestSensorSimulator(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_sim.db"
        seed_database(db_path=self.db_path, history_hours=2)
        self.repo = HydronexRepository(self.db_path)
        self.topo = NetworkTopology.from_repository(self.repo)
        self.sim = SensorSimulator(seed=123)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_diurnal_curve_peaks_higher_than_night(self) -> None:
        self.assertGreater(diurnal_multiplier(8), diurnal_multiplier(3))
        self.assertGreater(diurnal_multiplier(19), diurnal_multiplier(3))

    def test_zero_noise_baseline_conserves_mass_balance(self) -> None:
        batch = self.sim.simulate(self.topo, hour=10, noise_scale=0.0)
        self.assertEqual(len(batch.readings_by_code), 21)
        for road in self.topo.roads:
            inlet = sum(batch.readings_by_code[s.sensor_code] for s in road.inlet_sensors)
            consumed = sum(
                batch.readings_by_code[b.sensor.sensor_code]
                for b in road.buildings
                if b.sensor
            )
            outlet = sum(batch.readings_by_code[s.sensor_code] for s in road.outlet_sensors)
            self.assertAlmostEqual(inlet, consumed + outlet, places=1)

    def test_injected_leak_adds_expected_imbalance(self) -> None:
        batch = self.sim.simulate(
            self.topo, hour=12, noise_scale=0.0, injected_leaks={"R2": 22.5}
        )
        self.assertTrue(batch.is_injected_leak)
        r2 = self.topo.get_road_by_code("R2")
        assert r2 is not None
        inlet = sum(batch.readings_by_code[s.sensor_code] for s in r2.inlet_sensors)
        consumed = sum(
            batch.readings_by_code[b.sensor.sensor_code] for b in r2.buildings if b.sensor
        )
        outlet = sum(batch.readings_by_code[s.sensor_code] for s in r2.outlet_sensors)
        self.assertAlmostEqual(inlet - (consumed + outlet), 22.5, places=1)

    def test_manual_batch_builds_all_sensors(self) -> None:
        manual = {"S-R1-IN": 110.0, "S-R1-OUT": 20.0}
        batch = self.sim.build_manual_batch(self.topo, manual)
        self.assertEqual(batch.source, "manual")
        self.assertEqual(batch.readings_by_code["S-R1-IN"], 110.0)
        self.assertEqual(batch.readings_by_code["S-R1-OUT"], 20.0)
        self.assertEqual(len(batch.readings_by_code), 21)


if __name__ == "__main__":
    unittest.main()

