"""Dynamic network expansion and topology layout tests for Hydronex."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from backend.network_manager import NetworkManager
from database.repository import HydronexRepository
from database.seed import seed_database


class TestNetworkExpansion(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_network.db"
        seed_database(db_path=self.db_path, history_hours=4)
        self.repo = HydronexRepository(self.db_path)
        self.mgr = NetworkManager(self.repo)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_initial_sensor_breakdown(self) -> None:
        topo = self.mgr.get_topology()
        counts = topo.summary_counts()
        self.assertEqual(counts["roads"], 3)
        self.assertEqual(counts["buildings"], 15)
        self.assertEqual(counts["inlet_sensors"], 3)
        self.assertEqual(counts["building_sensors"], 15)
        self.assertEqual(counts["outlet_sensors"], 3)
        self.assertEqual(counts["sensors"], 21)

    def test_add_road_auto_provisions_sensors(self) -> None:
        res = self.mgr.add_road(
            name="Highland Avenue",
            initial_buildings=2,
            default_building_type="residential",
        )
        self.assertEqual(res["code"], "R4")
        self.assertEqual(len(res["created_buildings"]), 2)
        # 1 inlet + 1 outlet + 2 building sensors
        self.assertEqual(len(res["created_sensors"]), 4)

        topo = self.mgr.get_topology()
        counts = topo.summary_counts()
        self.assertEqual(counts["roads"], 4)
        self.assertEqual(counts["buildings"], 17)
        self.assertEqual(counts["sensors"], 25)

    def test_add_building_to_existing_road(self) -> None:
        r1 = self.repo.get_road_by_code("R1")
        assert r1 is not None
        res = self.mgr.add_building(
            road_id=r1["id"], name="New Annex", building_type="commercial", base_demand_lpm=15.0
        )
        self.assertEqual(res["sensor_code"], f"S-{res['code']}")
        self.assertIsNotNone(self.repo.get_sensor_by_code(res["sensor_code"]))

    def test_dynamic_layout_contains_all_nodes_and_edges(self) -> None:
        self.mgr.add_road(name="West Ring", initial_buildings=3)
        topo = self.mgr.get_topology()
        layout = topo.build_layout()
        node_ids = {n["id"] for n in layout["nodes"]}
        self.assertIn("HEADER", node_ids)
        self.assertIn("IN-R4", node_ids)
        self.assertIn("OUT-R4", node_ids)
        for edge in layout["edges"]:
            self.assertIn(edge["source"], node_ids)
            self.assertIn(edge["target"], node_ids)


if __name__ == "__main__":
    unittest.main()

