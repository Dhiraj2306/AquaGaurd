"""Central configuration and domain constants for Hydronex."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Hydronex"
APP_SUBTITLE = "Smart Water Leakage Detection & Management System"
APP_VERSION = "1.0.0"

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "database" / "aquaguard.db"

BUILDING_TYPES = (
    "residential",
    "commercial",
    "hospital",
    "school",
    "institutional",
    "industrial",
)

PIPE_MATERIALS = ("DI", "HDPE", "PVC", "CI", "Steel")

DEFAULT_DEMAND_BY_TYPE: dict[str, float] = {
    "residential": 13.0,
    "commercial": 16.5,
    "hospital": 21.0,
    "school": 18.0,
    "institutional": 12.0,
    "industrial": 24.0,
}

SEVERITY_LEVELS = ("normal", "minor", "moderate", "critical", "sensor_anomaly")

SEVERITY_ORDER: dict[str, int] = {
    "normal": 0,
    "sensor_anomaly": 1,
    "minor": 2,
    "moderate": 3,
    "critical": 4,
}

SEVERITY_COLORS: dict[str, str] = {
    "normal": "#059669",
    "minor": "#D97706",
    "moderate": "#EA580C",
    "critical": "#DC2626",
    "sensor_anomaly": "#7C3AED",
}

SEVERITY_LABELS: dict[str, str] = {
    "normal": "Normal",
    "minor": "Minor Leak",
    "moderate": "Moderate Leak",
    "critical": "Critical Leak",
    "sensor_anomaly": "Sensor Anomaly",
}

SCENARIO_PRESETS: dict[str, dict] = {
    "Normal Operation": {
        "description": "Balanced distribution across all roads with typical sensor noise.",
        "leaks": {},
        "fault_sensors": [],
    },
    "Slow Seepage — Park Street": {
        "description": "Gradual minor-to-moderate leak (~9.5 L/min) on Park Street.",
        "leaks": {"R2": 9.5},
        "fault_sensors": [],
    },
    "Moderate Leak — Main Avenue": {
        "description": "Noticeable main-line loss (~19 L/min) on Main Avenue.",
        "leaks": {"R1": 19.0},
        "fault_sensors": [],
    },
    "Pipe Burst — Lakeview Road": {
        "description": "Severe critical burst (~38 L/min) on Lakeview Road.",
        "leaks": {"R3": 38.0},
        "fault_sensors": [],
    },
    "Multi-Road Leakage": {
        "description": "Simultaneous moderate leak on Main Avenue and minor leak on Lakeview Road.",
        "leaks": {"R1": 17.5, "R3": 8.0},
        "fault_sensors": [],
    },
    "Sensor Calibration Drift": {
        "description": "Simulated negative imbalance on Main Avenue inlet meter.",
        "leaks": {"R1": -12.0},
        "fault_sensors": ["S-R1-IN"],
    },
}


@dataclass(frozen=True)
class DetectionThresholds:
    """Configurable thresholds for mass balance leak classification."""

    min_loss_lpm_tolerance: float = 3.0
    minor_loss_pct: float = 2.5
    moderate_loss_pct: float = 8.0
    critical_loss_pct: float = 15.0
    minor_loss_lpm: float = 3.5
    moderate_loss_lpm: float = 14.0
    critical_loss_lpm: float = 28.0
    anomaly_negative_lpm: float = -3.5
    anomaly_negative_pct: float = -2.5

    @classmethod
    def from_settings(cls, settings: dict[str, str]) -> "DetectionThresholds":
        """Build thresholds from persisted key-value system settings."""

        def _f(key: str, default: float) -> float:
            try:
                return float(settings.get(key, default))
            except (TypeError, ValueError):
                return default

        return cls(
            min_loss_lpm_tolerance=_f("min_loss_lpm_tolerance", cls.min_loss_lpm_tolerance),
            minor_loss_pct=_f("minor_loss_pct", cls.minor_loss_pct),
            moderate_loss_pct=_f("moderate_loss_pct", cls.moderate_loss_pct),
            critical_loss_pct=_f("critical_loss_pct", cls.critical_loss_pct),
            minor_loss_lpm=_f("minor_loss_lpm", cls.minor_loss_lpm),
            moderate_loss_lpm=_f("moderate_loss_lpm", cls.moderate_loss_lpm),
            critical_loss_lpm=_f("critical_loss_lpm", cls.critical_loss_lpm),
            anomaly_negative_lpm=_f("anomaly_negative_lpm", cls.anomaly_negative_lpm),
            anomaly_negative_pct=_f("anomaly_negative_pct", cls.anomaly_negative_pct),
        )

