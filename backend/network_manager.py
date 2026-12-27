"""Dynamic network management service for expanding Hydronex at runtime."""

from __future__ import annotations

from typing import Any

from backend.config import DEFAULT_DEMAND_BY_TYPE
from backend.network_model import NetworkTopology
from database.repository import HydronexRepository


class NetworkManager:
    """Manages roads, buildings, and virtual/IoT sensors dynamically."""

    def __init__(self, repo: HydronexRepository) -> None:
        self.repo = repo

    def get_topology(self, active_only: bool = False) -> NetworkTopology:
        return NetworkTopology.from_repository(self.repo, active_only=active_only)

    def next_road_code(self) -> str:
        existing = {r["code"].upper() for r in self.repo.list_roads()}
        idx = 1
        while f"R{idx}" in existing:
            idx += 1
        return f"R{idx}"

    def next_building_code(self, road_id: int) -> str:
        road = self.repo.get_road(road_id)
        if not road:
            raise ValueError(f"Road id {road_id} not found.")
        r_code = road["code"].upper()
        existing = {b["code"].upper() for b in self.repo.list_buildings(road_id=road_id)}
        idx = 1
        while f"{r_code}-B{idx}" in existing:
            idx += 1
        return f"{r_code}-B{idx}"

    def add_road(
        self,
        name: str,
        code: str | None = None,
        description: str = "",
        length_m: float = 500.0,
        diameter_mm: float = 200.0,
        material: str = "DI",
        initial_buildings: int = 0,
        default_building_type: str = "residential",
        auto_create_sensors: bool = True,
    ) -> dict[str, Any]:
        """Add a new road and automatically provision inlet, outlet & optional building sensors."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Road name is required.")

        r_code = (code or self.next_road_code()).strip().upper()
        if self.repo.get_road_by_code(r_code):
            raise ValueError(f"Road code '{r_code}' already exists.")

        road_id = self.repo.create_road(
            code=r_code,
            name=clean_name,
            description=description,
            length_m=length_m,
            diameter_mm=diameter_mm,
            material=material,
            status="active",
        )

        created_sensors: list[str] = []
        if auto_create_sensors:
            in_code = f"S-{r_code}-IN"
            out_code = f"S-{r_code}-OUT"
            self.repo.create_sensor(
                sensor_code=in_code,
                name=f"{clean_name} Inlet Meter",
                sensor_type="inlet",
                road_id=road_id,
                noise_std=0.35,
            )
            self.repo.create_sensor(
                sensor_code=out_code,
                name=f"{clean_name} End-Outlet Meter",
                sensor_type="outlet",
                road_id=road_id,
                noise_std=0.30,
            )
            created_sensors.extend([in_code, out_code])

        created_buildings: list[str] = []
        base_demand = DEFAULT_DEMAND_BY_TYPE.get(default_building_type, 13.0)
        for i in range(1, max(0, int(initial_buildings)) + 1):
            b_res = self.add_building(
                road_id=road_id,
                name=f"{clean_name} Unit {i}",
                building_type=default_building_type,
                base_demand_lpm=base_demand,
                occupants=35,
                auto_create_sensor=auto_create_sensors,
            )
            created_buildings.append(b_res["code"])
            if b_res.get("sensor_code"):
                created_sensors.append(b_res["sensor_code"])

        return {
            "road_id": road_id,
            "code": r_code,
            "name": clean_name,
            "created_buildings": created_buildings,
            "created_sensors": created_sensors,
        }

    def add_building(
        self,
        road_id: int,
        name: str,
        code: str | None = None,
        building_type: str = "residential",
        base_demand_lpm: float = 13.0,
        occupants: int = 30,
        auto_create_sensor: bool = True,
    ) -> dict[str, Any]:
        """Add a building to a road and automatically provision its supply sensor."""
        road = self.repo.get_road(road_id)
        if not road:
            raise ValueError(f"Road id {road_id} not found.")
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Building name is required.")
        if base_demand_lpm < 0:
            raise ValueError("Base demand must be non-negative.")

        b_code = (code or self.next_building_code(road_id)).strip().upper()
        building_id = self.repo.create_building(
            road_id=road_id,
            code=b_code,
            name=clean_name,
            building_type=building_type,
            base_demand_lpm=base_demand_lpm,
            occupants=occupants,
            status="active",
        )

        sensor_code: str | None = None
        if auto_create_sensor:
            sensor_code = f"S-{b_code}"
            self.repo.create_sensor(
                sensor_code=sensor_code,
                name=f"{clean_name} Supply Meter",
                sensor_type="building",
                road_id=road_id,
                building_id=building_id,
                noise_std=0.25,
            )

        return {
            "building_id": building_id,
            "road_id": road_id,
            "code": b_code,
            "name": clean_name,
            "sensor_code": sensor_code,
        }

    def add_sensor(
        self,
        sensor_code: str,
        name: str,
        sensor_type: str,
        road_id: int,
        building_id: int | None = None,
        unit: str = "L/min",
        noise_std: float = 0.35,
        calibration_offset: float = 0.0,
    ) -> int:
        if sensor_type not in ("inlet", "building", "outlet"):
            raise ValueError("sensor_type must be 'inlet', 'building', or 'outlet'.")
        if self.repo.get_sensor_by_code(sensor_code):
            raise ValueError(f"Sensor code '{sensor_code}' already exists.")
        return self.repo.create_sensor(
            sensor_code=sensor_code,
            name=name,
            sensor_type=sensor_type,
            road_id=road_id,
            building_id=building_id,
            unit=unit,
            noise_std=noise_std,
            calibration_offset=calibration_offset,
            status="active",
        )

    def remove_road(self, road_id: int) -> bool:
        return self.repo.delete_road(road_id)

    def remove_building(self, building_id: int) -> bool:
        return self.repo.delete_building(building_id)

    def set_road_status(self, road_id: int, status: str) -> bool:
        if status not in ("active", "maintenance", "inactive"):
            raise ValueError(f"Invalid road status: {status}")
        return self.repo.update_road(road_id, status=status)

    def set_sensor_status(self, sensor_id: int, status: str) -> bool:
        if status not in ("active", "inactive", "fault"):
            raise ValueError(f"Invalid sensor status: {status}")
        return self.repo.update_sensor(sensor_id, status=status)

