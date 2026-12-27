"""Database layer tests for Hydronex."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from database.repository import HydronexRepository
from database.seed import seed_database


class TestDatabaseLayer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_aquaguard.db"
        self.seed_info = seed_database(db_path=self.db_path, history_hours=12)
        self.repo = HydronexRepository(self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_initial_seed_topology_counts(self) -> None:
        self.assertTrue(self.seed_info["seeded"])
        counts = self.repo.get_counts()
        self.assertEqual(counts["roads"], 3)
        self.assertEqual(counts["buildings"], 15)
        self.assertEqual(counts["sensors"], 21)
        self.assertEqual(counts["batches"], 12)

    def test_seed_is_idempotent(self) -> None:
        second = seed_database(db_path=self.db_path, history_hours=12)
        self.assertFalse(second["seeded"])
        counts = self.repo.get_counts()
        self.assertEqual(counts["roads"], 3)
        self.assertEqual(counts["sensors"], 21)

    def test_crud_settings_and_tickets(self) -> None:
        self.repo.set_setting("minor_loss_pct", 3.5)
        self.assertEqual(self.repo.get_settings()["minor_loss_pct"], "3.5")

        roads = self.repo.list_roads()
        t_id = self.repo.create_ticket(
            title="Inspect valve",
            road_id=roads[0]["id"],
            priority="high",
            assigned_to="Crew A",
        )
        tickets = self.repo.list_tickets()
        self.assertTrue(any(t["id"] == t_id for t in tickets))

        self.assertTrue(self.repo.update_ticket(t_id, status="completed"))
        done = [t for t in self.repo.list_tickets() if t["id"] == t_id][0]
        self.assertEqual(done["status"], "completed")
        self.assertIsNotNone(done["completed_at"])

    def test_delete_road_cascades_buildings_and_sensors(self) -> None:
        r_id = self.repo.create_road(code="R9", name="Temp Road")
        b_id = self.repo.create_building(road_id=r_id, code="R9-B1", name="Temp Bldg")
        self.repo.create_sensor("S-R9-IN", "Temp In", "inlet", r_id)
        self.repo.create_sensor("S-R9-B1", "Temp B1", "building", r_id, building_id=b_id)
        self.repo.create_sensor("S-R9-OUT", "Temp Out", "outlet", r_id)

        self.assertTrue(self.repo.delete_road(r_id))
        self.assertIsNone(self.repo.get_road(r_id))
        self.assertEqual(len(self.repo.list_buildings(road_id=r_id)), 0)
        self.assertEqual(len(self.repo.list_sensors(road_id=r_id)), 0)


if __name__ == "__main__":
    unittest.main()

