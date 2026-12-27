"""Alert lifecycle management and maintenance escalation for Hydronex."""

from __future__ import annotations

from typing import Any

from backend.config import SEVERITY_LABELS, SEVERITY_ORDER
from backend.network_model import RoadBalanceResult
from database.repository import HydronexRepository


class AlertManager:
    """Handles deduplicated alert creation, status transitions, and ticket escalation."""

    def __init__(self, repo: HydronexRepository) -> None:
        self.repo = repo

    def process_road_result(
        self,
        result: RoadBalanceResult,
        leak_event_id: int | None,
        timestamp: str,
    ) -> int | None:
        """Create or update an alert for a road balance result.

        Deduplicates against any existing open/acknowledged alert on the same road
        so continuous monitoring updates severity & metrics rather than flooding alerts.
        """
        if result.severity == "normal":
            return None

        label = SEVERITY_LABELS.get(result.severity, result.severity.title())
        title = f"{label} — {result.road_name}"
        existing = self.repo.find_open_alert_for_road(result.road_id)

        if existing:
            prev_rank = SEVERITY_ORDER.get(existing["severity"], 0)
            new_rank = SEVERITY_ORDER.get(result.severity, 0)
            updated_severity = (
                result.severity if new_rank >= prev_rank else existing["severity"]
            )
            self.repo.update_alert(
                existing["id"],
                severity=updated_severity,
                title=title if new_rank >= prev_rank else existing["title"],
                message=result.description,
                leak_event_id=leak_event_id,
            )
            return int(existing["id"])

        return self.repo.create_alert(
            road_id=result.road_id,
            severity=result.severity,
            title=title,
            message=result.description,
            leak_event_id=leak_event_id,
            timestamp=timestamp,
            status="open",
        )

    def acknowledge_alert(
        self, alert_id: int, acknowledged_by: str = "Operator", notes: str = ""
    ) -> bool:
        return self.repo.update_alert(
            alert_id,
            status="acknowledged",
            acknowledged_by=acknowledged_by,
            notes=notes if notes else None,
        )

    def resolve_alert(self, alert_id: int, notes: str = "") -> bool:
        return self.repo.update_alert(
            alert_id,
            status="resolved",
            notes=notes if notes else None,
        )

    def reopen_alert(self, alert_id: int) -> bool:
        return self.repo.update_alert(alert_id, status="open")

    def escalate_to_ticket(
        self,
        alert: dict[str, Any],
        assigned_to: str = "Field Team",
        extra_notes: str = "",
    ) -> int:
        """Create a maintenance ticket linked directly to an alert."""
        severity = alert.get("severity", "minor")
        priority_map = {
            "critical": "critical",
            "moderate": "high",
            "minor": "medium",
            "sensor_anomaly": "medium",
        }
        priority = priority_map.get(severity, "medium")
        desc_parts = [alert.get("message", "")]
        if extra_notes.strip():
            desc_parts.append(f"Notes: {extra_notes.strip()}")
        ticket_id = self.repo.create_ticket(
            title=f"Investigate: {alert.get('title', 'Leak Alert')}",
            description="\n\n".join(p for p in desc_parts if p),
            road_id=alert.get("road_id"),
            leak_event_id=alert.get("leak_event_id"),
            alert_id=alert.get("id"),
            priority=priority,
            status="open",
            assigned_to=assigned_to,
        )
        self.repo.update_alert(alert["id"], status="acknowledged", acknowledged_by=assigned_to)
        return ticket_id

