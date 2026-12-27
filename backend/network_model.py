"""Domain models and dynamic network topology graph helpers for Hydronex."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from database.repository import HydronexRepository


@dataclass
class SensorNode:
    id: int
    sensor_code: str
    name: str
    sensor_type: str  # 'inlet' | 'building' | 'outlet'
    road_id: int
    building_id: int | None
    unit: str = "L/min"
    noise_std: float = 0.35
    calibration_offset: float = 0.0
    status: str = "active"


@dataclass
class BuildingNode:
    id: int
    road_id: int
    code: str
    name: str
    building_type: str
    base_demand_lpm: float
    occupants: int
    status: str
    sequence_order: int
    sensor: SensorNode | None = None


@dataclass
class RoadNode:
    id: int
    code: str
    name: str
    description: str
    length_m: float
    diameter_mm: float
    material: str
    status: str
    x_order: int
    inlet_sensors: list[SensorNode] = field(default_factory=list)
    outlet_sensors: list[SensorNode] = field(default_factory=list)
    buildings: list[BuildingNode] = field(default_factory=list)
    extra_sensors: list[SensorNode] = field(default_factory=list)

    @property
    def all_sensors(self) -> list[SensorNode]:
        items = list(self.inlet_sensors)
        for b in self.buildings:
            if b.sensor is not None:
                items.append(b.sensor)
        items.extend(self.outlet_sensors)
        items.extend(self.extra_sensors)
        return items

    @property
    def active_buildings(self) -> list[BuildingNode]:
        return [b for b in self.buildings if b.status == "active"]


@dataclass
class RoadBalanceResult:
    """Mass balance analysis result for a single road."""

    road_id: int
    road_code: str
    road_name: str
    inlet_flow_lpm: float
    consumed_flow_lpm: float
    outlet_flow_lpm: float
    imbalance_lpm: float
    loss_pct: float
    severity: str
    confidence: float
    daily_projected_loss_l: float
    suspected_zone: str
    description: str
    building_flows: dict[str, float] = field(default_factory=dict)
    fault_sensors: list[str] = field(default_factory=list)

    @property
    def is_leak(self) -> bool:
        return self.severity in ("minor", "moderate", "critical")

    @property
    def is_anomaly(self) -> bool:
        return self.severity == "sensor_anomaly"

    def to_dict(self) -> dict[str, Any]:
        return {
            "road_id": self.road_id,
            "road_code": self.road_code,
            "road_name": self.road_name,
            "inlet_flow_lpm": round(self.inlet_flow_lpm, 2),
            "consumed_flow_lpm": round(self.consumed_flow_lpm, 2),
            "outlet_flow_lpm": round(self.outlet_flow_lpm, 2),
            "imbalance_lpm": round(self.imbalance_lpm, 2),
            "loss_pct": round(self.loss_pct, 2),
            "severity": self.severity,
            "confidence": round(self.confidence, 2),
            "daily_projected_loss_l": round(self.daily_projected_loss_l, 1),
            "suspected_zone": self.suspected_zone,
            "description": self.description,
            "is_leak": self.is_leak,
            "is_anomaly": self.is_anomaly,
            "fault_sensors": list(self.fault_sensors),
        }


@dataclass
class SystemBalanceResult:
    """Aggregated mass balance result across the entire water network."""

    batch_id: str
    timestamp: str
    total_inlet_lpm: float
    total_consumed_lpm: float
    total_outlet_lpm: float
    total_imbalance_lpm: float
    system_loss_pct: float
    worst_severity: str
    suspected_roads: list[str]
    road_results: list[RoadBalanceResult]

    @property
    def active_leak_count(self) -> int:
        return sum(1 for r in self.road_results if r.is_leak)

    @property
    def anomaly_count(self) -> int:
        return sum(1 for r in self.road_results if r.is_anomaly)

    @property
    def total_daily_projected_loss_l(self) -> float:
        return sum(max(0.0, r.daily_projected_loss_l) for r in self.road_results if r.is_leak)

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "timestamp": self.timestamp,
            "total_inlet_lpm": round(self.total_inlet_lpm, 2),
            "total_consumed_lpm": round(self.total_consumed_lpm, 2),
            "total_outlet_lpm": round(self.total_outlet_lpm, 2),
            "total_imbalance_lpm": round(self.total_imbalance_lpm, 2),
            "system_loss_pct": round(self.system_loss_pct, 2),
            "worst_severity": self.worst_severity,
            "active_leak_count": self.active_leak_count,
            "anomaly_count": self.anomaly_count,
            "suspected_roads": list(self.suspected_roads),
            "road_results": [r.to_dict() for r in self.road_results],
        }


class NetworkTopology:
    """In-memory dynamic representation of the Hydronex distribution network."""

    def __init__(self, roads: list[RoadNode]) -> None:
        self.roads = roads

    @classmethod
    def from_repository(
        cls, repo: HydronexRepository, active_only: bool = False
    ) -> "NetworkTopology":
        road_rows = repo.list_roads(status="active" if active_only else None)
        building_rows = repo.list_buildings(status="active" if active_only else None)
        sensor_rows = repo.list_sensors()

        road_map: dict[int, RoadNode] = {}
        for r in road_rows:
            road_map[r["id"]] = RoadNode(
                id=r["id"],
                code=r["code"],
                name=r["name"],
                description=r.get("description", ""),
                length_m=float(r.get("length_m", 500.0)),
                diameter_mm=float(r.get("diameter_mm", 200.0)),
                material=r.get("material", "DI"),
                status=r["status"],
                x_order=int(r.get("x_order", 1)),
            )

        building_map: dict[int, BuildingNode] = {}
        for b in building_rows:
            if b["road_id"] not in road_map:
                continue
            b_node = BuildingNode(
                id=b["id"],
                road_id=b["road_id"],
                code=b["code"],
                name=b["name"],
                building_type=b["building_type"],
                base_demand_lpm=float(b["base_demand_lpm"]),
                occupants=int(b["occupants"]),
                status=b["status"],
                sequence_order=int(b.get("sequence_order", 1)),
            )
            building_map[b["id"]] = b_node
            road_map[b["road_id"]].buildings.append(b_node)

        for s in sensor_rows:
            if s["road_id"] not in road_map:
                continue
            s_node = SensorNode(
                id=s["id"],
                sensor_code=s["sensor_code"],
                name=s["name"],
                sensor_type=s["sensor_type"],
                road_id=s["road_id"],
                building_id=s.get("building_id"),
                unit=s.get("unit", "L/min"),
                noise_std=float(s.get("noise_std", 0.35)),
                calibration_offset=float(s.get("calibration_offset", 0.0)),
                status=s["status"],
            )
            road = road_map[s["road_id"]]
            if s_node.sensor_type == "inlet":
                road.inlet_sensors.append(s_node)
            elif s_node.sensor_type == "outlet":
                road.outlet_sensors.append(s_node)
            elif s_node.sensor_type == "building" and s_node.building_id in building_map:
                b_node = building_map[s_node.building_id]
                if b_node.sensor is None:
                    b_node.sensor = s_node
                else:
                    road.extra_sensors.append(s_node)
            else:
                road.extra_sensors.append(s_node)

        return cls(list(road_map.values()))

    @property
    def all_buildings(self) -> list[BuildingNode]:
        items: list[BuildingNode] = []
        for r in self.roads:
            items.extend(r.buildings)
        return items

    @property
    def all_sensors(self) -> list[SensorNode]:
        items: list[SensorNode] = []
        for r in self.roads:
            items.extend(r.all_sensors)
        return items

    def get_road_by_code(self, code: str) -> RoadNode | None:
        code_u = code.upper()
        for r in self.roads:
            if r.code.upper() == code_u:
                return r
        return None

    def get_sensor_by_code(self, sensor_code: str) -> SensorNode | None:
        code_u = sensor_code.upper()
        for s in self.all_sensors:
            if s.sensor_code.upper() == code_u:
                return s
        return None

    def summary_counts(self) -> dict[str, int]:
        return {
            "roads": len(self.roads),
            "buildings": len(self.all_buildings),
            "sensors": len(self.all_sensors),
            "inlet_sensors": sum(len(r.inlet_sensors) for r in self.roads),
            "building_sensors": sum(
                1 for b in self.all_buildings if b.sensor is not None
            ),
            "outlet_sensors": sum(len(r.outlet_sensors) for r in self.roads),
        }

    def build_layout(self) -> dict[str, Any]:
        """Compute dynamic 2D schematic coordinates for any number of roads & buildings."""
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        n_roads = max(1, len(self.roads))
        y_spacing = 3.2
        total_height = (n_roads - 1) * y_spacing
        y_center = total_height / 2.0

        nodes.append(
            {
                "id": "HEADER",
                "label": "Main Supply\nReservoir",
                "kind": "source",
                "x": 0.0,
                "y": y_center,
                "road_code": None,
                "sensor_code": None,
            }
        )

        for r_idx, road in enumerate(self.roads):
            y_pos = total_height - r_idx * y_spacing
            inlet_code = road.inlet_sensors[0].sensor_code if road.inlet_sensors else None
            outlet_code = road.outlet_sensors[0].sensor_code if road.outlet_sensors else None

            inlet_id = f"IN-{road.code}"
            nodes.append(
                {
                    "id": inlet_id,
                    "label": f"{road.code} Inlet\n({inlet_code or 'N/A'})",
                    "kind": "inlet",
                    "x": 1.8,
                    "y": y_pos,
                    "road_code": road.code,
                    "road_name": road.name,
                    "sensor_code": inlet_code,
                }
            )
            edges.append(
                {
                    "source": "HEADER",
                    "target": inlet_id,
                    "kind": "trunk",
                    "road_code": road.code,
                }
            )

            prev_junc_id = inlet_id
            b_count = len(road.buildings)
            for b_idx, b in enumerate(road.buildings, start=1):
                x_pos = 1.8 + b_idx * 1.55
                junc_id = f"J-{b.code}"
                b_node_id = f"B-{b.code}"
                b_sensor_code = b.sensor.sensor_code if b.sensor else None

                nodes.append(
                    {
                        "id": junc_id,
                        "label": f"{b.code}",
                        "kind": "junction",
                        "x": x_pos,
                        "y": y_pos,
                        "road_code": road.code,
                        "road_name": road.name,
                        "sensor_code": None,
                    }
                )
                edges.append(
                    {
                        "source": prev_junc_id,
                        "target": junc_id,
                        "kind": "main_pipe",
                        "road_code": road.code,
                    }
                )

                nodes.append(
                    {
                        "id": b_node_id,
                        "label": f"{b.code}\n{b.name}",
                        "kind": "building",
                        "x": x_pos,
                        "y": y_pos - 0.95,
                        "road_code": road.code,
                        "road_name": road.name,
                        "building_code": b.code,
                        "building_name": b.name,
                        "building_type": b.building_type,
                        "sensor_code": b_sensor_code,
                    }
                )
                edges.append(
                    {
                        "source": junc_id,
                        "target": b_node_id,
                        "kind": "service",
                        "road_code": road.code,
                        "sensor_code": b_sensor_code,
                    }
                )
                prev_junc_id = junc_id

            outlet_x = 1.8 + (b_count + 1) * 1.55
            outlet_id = f"OUT-{road.code}"
            nodes.append(
                {
                    "id": outlet_id,
                    "label": f"{road.code} Outlet\n({outlet_code or 'N/A'})",
                    "kind": "outlet",
                    "x": outlet_x,
                    "y": y_pos,
                    "road_code": road.code,
                    "road_name": road.name,
                    "sensor_code": outlet_code,
                }
            )
            edges.append(
                {
                    "source": prev_junc_id,
                    "target": outlet_id,
                    "kind": "main_pipe",
                    "road_code": road.code,
                }
            )

        return {"nodes": nodes, "edges": edges}

