"""Data access repository for Hydronex SQLite persistence."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from database.db import get_connection, init_db, resolve_db_path, transaction


def utc_now_iso() -> str:
    """Return an ISO-8601 timestamp string (second precision, local-friendly UTC)."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class HydronexRepository:
    """Encapsulates all SQL CRUD and analytical queries for Hydronex."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = resolve_db_path(db_path)
        init_db(self.db_path)

    def _connect(self):
        return get_connection(self.db_path)

    # ------------------------------------------------------------------
    # Counts & metadata
    # ------------------------------------------------------------------
    def get_counts(self) -> dict[str, int]:
        """Return row counts for primary entities."""
        conn = self._connect()
        try:
            tables = {
                "roads": "SELECT COUNT(*) FROM roads",
                "active_roads": "SELECT COUNT(*) FROM roads WHERE status = 'active'",
                "buildings": "SELECT COUNT(*) FROM buildings",
                "active_buildings": "SELECT COUNT(*) FROM buildings WHERE status = 'active'",
                "sensors": "SELECT COUNT(*) FROM sensors",
                "active_sensors": "SELECT COUNT(*) FROM sensors WHERE status = 'active'",
                "readings": "SELECT COUNT(*) FROM sensor_readings",
                "batches": "SELECT COUNT(DISTINCT batch_id) FROM sensor_readings",
                "leak_events": "SELECT COUNT(*) FROM leak_events",
                "open_alerts": "SELECT COUNT(*) FROM alerts WHERE status = 'open'",
                "open_tickets": "SELECT COUNT(*) FROM maintenance_tickets WHERE status IN ('open', 'in_progress')",
            }
            return {
                key: int(conn.execute(sql).fetchone()[0])
                for key, sql in tables.items()
            }
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    def get_settings(self) -> dict[str, str]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT key, value FROM system_settings").fetchall()
            return {r["key"]: r["value"] for r in rows}
        finally:
            conn.close()

    def set_setting(self, key: str, value: Any) -> None:
        with transaction(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO system_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                (key, str(value), utc_now_iso()),
            )

    def set_settings_bulk(self, settings: dict[str, Any]) -> None:
        now = utc_now_iso()
        with transaction(self.db_path) as conn:
            conn.executemany(
                """
                INSERT INTO system_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
                """,
                [(k, str(v), now) for k, v in settings.items()],
            )

    # ------------------------------------------------------------------
    # Roads
    # ------------------------------------------------------------------
    def list_roads(self, status: str | None = None) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            if status:
                rows = conn.execute(
                    "SELECT * FROM roads WHERE status = ? ORDER BY x_order, id",
                    (status,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM roads ORDER BY x_order, id"
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_road(self, road_id: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM roads WHERE id = ?", (road_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def get_road_by_code(self, code: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM roads WHERE UPPER(code) = UPPER(?)", (code,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def create_road(
        self,
        code: str,
        name: str,
        description: str = "",
        length_m: float = 500.0,
        diameter_mm: float = 200.0,
        material: str = "DI",
        status: str = "active",
        x_order: int | None = None,
    ) -> int:
        with transaction(self.db_path) as conn:
            if x_order is None:
                max_order = conn.execute(
                    "SELECT COALESCE(MAX(x_order), 0) FROM roads"
                ).fetchone()[0]
                x_order = int(max_order) + 1
            cur = conn.execute(
                """
                INSERT INTO roads (code, name, description, length_m, diameter_mm, material, status, x_order, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    code.strip().upper(),
                    name.strip(),
                    description.strip(),
                    float(length_m),
                    float(diameter_mm),
                    material.strip(),
                    status,
                    int(x_order),
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def update_road(self, road_id: int, **fields: Any) -> bool:
        allowed = {"name", "description", "length_m", "diameter_mm", "material", "status", "x_order"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return False
        clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [road_id]
        with transaction(self.db_path) as conn:
            cur = conn.execute(f"UPDATE roads SET {clause} WHERE id = ?", params)
            return cur.rowcount > 0

    def delete_road(self, road_id: int) -> bool:
        with transaction(self.db_path) as conn:
            cur = conn.execute("DELETE FROM roads WHERE id = ?", (road_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Buildings
    # ------------------------------------------------------------------
    def list_buildings(
        self, road_id: int | None = None, status: str | None = None
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            sql = """
                SELECT b.*, r.code AS road_code, r.name AS road_name
                FROM buildings b
                JOIN roads r ON r.id = b.road_id
                WHERE 1=1
            """
            params: list[Any] = []
            if road_id is not None:
                sql += " AND b.road_id = ?"
                params.append(road_id)
            if status:
                sql += " AND b.status = ?"
                params.append(status)
            sql += " ORDER BY r.x_order, b.sequence_order, b.id"
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_building(self, building_id: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM buildings WHERE id = ?", (building_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def create_building(
        self,
        road_id: int,
        code: str,
        name: str,
        building_type: str = "residential",
        base_demand_lpm: float = 12.0,
        occupants: int = 25,
        status: str = "active",
        sequence_order: int | None = None,
    ) -> int:
        with transaction(self.db_path) as conn:
            if sequence_order is None:
                max_seq = conn.execute(
                    "SELECT COALESCE(MAX(sequence_order), 0) FROM buildings WHERE road_id = ?",
                    (road_id,),
                ).fetchone()[0]
                sequence_order = int(max_seq) + 1
            cur = conn.execute(
                """
                INSERT INTO buildings (road_id, code, name, building_type, base_demand_lpm, occupants, status, sequence_order, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(road_id),
                    code.strip().upper(),
                    name.strip(),
                    building_type.strip().lower(),
                    float(base_demand_lpm),
                    int(occupants),
                    status,
                    int(sequence_order),
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def update_building(self, building_id: int, **fields: Any) -> bool:
        allowed = {"name", "building_type", "base_demand_lpm", "occupants", "status", "sequence_order"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return False
        clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [building_id]
        with transaction(self.db_path) as conn:
            cur = conn.execute(f"UPDATE buildings SET {clause} WHERE id = ?", params)
            return cur.rowcount > 0

    def delete_building(self, building_id: int) -> bool:
        with transaction(self.db_path) as conn:
            cur = conn.execute("DELETE FROM buildings WHERE id = ?", (building_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Sensors
    # ------------------------------------------------------------------
    def list_sensors(
        self,
        road_id: int | None = None,
        sensor_type: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            sql = """
                SELECT s.*,
                       r.code AS road_code,
                       r.name AS road_name,
                       b.code AS building_code,
                       b.name AS building_name
                FROM sensors s
                JOIN roads r ON r.id = s.road_id
                LEFT JOIN buildings b ON b.id = s.building_id
                WHERE 1=1
            """
            params: list[Any] = []
            if road_id is not None:
                sql += " AND s.road_id = ?"
                params.append(road_id)
            if sensor_type:
                sql += " AND s.sensor_type = ?"
                params.append(sensor_type)
            if status:
                sql += " AND s.status = ?"
                params.append(status)
            sql += """
                ORDER BY
                    r.x_order,
                    CASE s.sensor_type
                        WHEN 'inlet' THEN 0
                        WHEN 'building' THEN 1
                        ELSE 2
                    END,
                    COALESCE(b.sequence_order, 0),
                    s.id
            """
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_sensor_by_code(self, sensor_code: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM sensors WHERE UPPER(sensor_code) = UPPER(?)",
                (sensor_code,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def create_sensor(
        self,
        sensor_code: str,
        name: str,
        sensor_type: str,
        road_id: int,
        building_id: int | None = None,
        unit: str = "L/min",
        noise_std: float = 0.35,
        calibration_offset: float = 0.0,
        status: str = "active",
    ) -> int:
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO sensors (sensor_code, name, sensor_type, road_id, building_id, unit, noise_std, calibration_offset, status, installed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sensor_code.strip().upper(),
                    name.strip(),
                    sensor_type,
                    int(road_id),
                    int(building_id) if building_id is not None else None,
                    unit,
                    float(noise_std),
                    float(calibration_offset),
                    status,
                    utc_now_iso(),
                ),
            )
            return int(cur.lastrowid)

    def update_sensor(self, sensor_id: int, **fields: Any) -> bool:
        allowed = {"name", "noise_std", "calibration_offset", "status", "unit"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return False
        clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [sensor_id]
        with transaction(self.db_path) as conn:
            cur = conn.execute(f"UPDATE sensors SET {clause} WHERE id = ?", params)
            return cur.rowcount > 0

    def delete_sensor(self, sensor_id: int) -> bool:
        with transaction(self.db_path) as conn:
            cur = conn.execute("DELETE FROM sensors WHERE id = ?", (sensor_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Sensor readings
    # ------------------------------------------------------------------
    def insert_readings_batch(
        self,
        batch_id: str,
        timestamp: str,
        readings: Iterable[tuple[int, float]],
        source: str = "auto",
        is_injected_leak: bool = False,
    ) -> int:
        flag = 1 if is_injected_leak else 0
        rows = [
            (batch_id, timestamp, int(sensor_id), max(0.0, float(flow)), source, flag)
            for sensor_id, flow in readings
        ]
        if not rows:
            return 0
        with transaction(self.db_path) as conn:
            conn.executemany(
                """
                INSERT INTO sensor_readings (batch_id, timestamp, sensor_id, flow_rate_lpm, source, is_injected_leak)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def get_latest_batch_id(self) -> str | None:
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT batch_id FROM sensor_readings
                ORDER BY timestamp DESC, id DESC
                LIMIT 1
                """
            ).fetchone()
            return str(row["batch_id"]) if row else None
        finally:
            conn.close()

    def get_readings_for_batch(self, batch_id: str) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT sr.*, s.sensor_code, s.name AS sensor_name, s.sensor_type,
                       s.road_id, s.building_id, r.code AS road_code, r.name AS road_name,
                       b.code AS building_code, b.name AS building_name
                FROM sensor_readings sr
                JOIN sensors s ON s.id = sr.sensor_id
                JOIN roads r ON r.id = s.road_id
                LEFT JOIN buildings b ON b.id = s.building_id
                WHERE sr.batch_id = ?
                ORDER BY r.x_order, s.id
                """,
                (batch_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_readings_history(
        self,
        limit_batches: int = 200,
        road_id: int | None = None,
        since: str | None = None,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            batch_sql = """
                SELECT batch_id, MAX(timestamp) AS ts
                FROM sensor_readings
                WHERE 1=1
            """
            bparams: list[Any] = []
            if since:
                batch_sql += " AND timestamp >= ?"
                bparams.append(since)
            batch_sql += " GROUP BY batch_id ORDER BY ts DESC LIMIT ?"
            bparams.append(int(limit_batches))
            batch_rows = conn.execute(batch_sql, bparams).fetchall()
            if not batch_rows:
                return []
            batch_ids = [r["batch_id"] for r in batch_rows]
            placeholders = ",".join("?" for _ in batch_ids)

            sql = f"""
                SELECT sr.batch_id, sr.timestamp, sr.sensor_id, sr.flow_rate_lpm,
                       sr.source, sr.is_injected_leak,
                       s.sensor_code, s.sensor_type, s.road_id, s.building_id,
                       r.code AS road_code, r.name AS road_name
                FROM sensor_readings sr
                JOIN sensors s ON s.id = sr.sensor_id
                JOIN roads r ON r.id = s.road_id
                WHERE sr.batch_id IN ({placeholders})
            """
            params: list[Any] = list(batch_ids)
            if road_id is not None:
                sql += " AND s.road_id = ?"
                params.append(road_id)
            sql += " ORDER BY sr.timestamp ASC, r.x_order ASC, s.id ASC"
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Leak events
    # ------------------------------------------------------------------
    def insert_leak_event(
        self,
        batch_id: str,
        timestamp: str,
        road_id: int,
        severity: str,
        inlet_flow_lpm: float,
        consumed_flow_lpm: float,
        outlet_flow_lpm: float,
        loss_lpm: float,
        loss_pct: float,
        confidence: float = 0.0,
        status: str = "active",
        suspected_zone: str = "",
        description: str = "",
    ) -> int:
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO leak_events (
                    batch_id, timestamp, road_id, severity,
                    inlet_flow_lpm, consumed_flow_lpm, outlet_flow_lpm,
                    loss_lpm, loss_pct, confidence, status, suspected_zone, description
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    timestamp,
                    int(road_id),
                    severity,
                    round(float(inlet_flow_lpm), 3),
                    round(float(consumed_flow_lpm), 3),
                    round(float(outlet_flow_lpm), 3),
                    round(float(loss_lpm), 3),
                    round(float(loss_pct), 3),
                    round(float(confidence), 3),
                    status,
                    suspected_zone,
                    description,
                ),
            )
            return int(cur.lastrowid)

    def list_leak_events(
        self,
        limit: int = 300,
        road_id: int | None = None,
        severity: str | None = None,
        status: str | None = None,
        since: str | None = None,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            sql = """
                SELECT le.*, r.code AS road_code, r.name AS road_name
                FROM leak_events le
                JOIN roads r ON r.id = le.road_id
                WHERE 1=1
            """
            params: list[Any] = []
            if road_id is not None:
                sql += " AND le.road_id = ?"
                params.append(road_id)
            if severity:
                sql += " AND le.severity = ?"
                params.append(severity)
            if status:
                sql += " AND le.status = ?"
                params.append(status)
            if since:
                sql += " AND le.timestamp >= ?"
                params.append(since)
            sql += " ORDER BY le.timestamp DESC, le.id DESC LIMIT ?"
            params.append(int(limit))
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def update_leak_event_status(
        self, leak_event_id: int, status: str, notes: str = ""
    ) -> bool:
        resolved_at = utc_now_iso() if status == "resolved" else None
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                UPDATE leak_events
                SET status = ?,
                    resolved_at = COALESCE(?, resolved_at),
                    notes = CASE WHEN ? != '' THEN ? ELSE notes END
                WHERE id = ?
                """,
                (status, resolved_at, notes, notes, leak_event_id),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Alerts
    # ------------------------------------------------------------------
    def create_alert(
        self,
        road_id: int,
        severity: str,
        title: str,
        message: str,
        leak_event_id: int | None = None,
        timestamp: str | None = None,
        status: str = "open",
    ) -> int:
        ts = timestamp or utc_now_iso()
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO alerts (leak_event_id, timestamp, road_id, severity, title, message, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (leak_event_id, ts, int(road_id), severity, title, message, status),
            )
            return int(cur.lastrowid)

    def find_open_alert_for_road(self, road_id: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT * FROM alerts
                WHERE road_id = ? AND status IN ('open', 'acknowledged')
                ORDER BY timestamp DESC, id DESC
                LIMIT 1
                """,
                (road_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def list_alerts(
        self,
        status: str | None = None,
        severity: str | None = None,
        road_id: int | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            sql = """
                SELECT a.*, r.code AS road_code, r.name AS road_name,
                       le.loss_lpm, le.loss_pct, le.confidence, le.suspected_zone
                FROM alerts a
                JOIN roads r ON r.id = a.road_id
                LEFT JOIN leak_events le ON le.id = a.leak_event_id
                WHERE 1=1
            """
            params: list[Any] = []
            if status:
                sql += " AND a.status = ?"
                params.append(status)
            if severity:
                sql += " AND a.severity = ?"
                params.append(severity)
            if road_id is not None:
                sql += " AND a.road_id = ?"
                params.append(road_id)
            sql += " ORDER BY a.timestamp DESC, a.id DESC LIMIT ?"
            params.append(int(limit))
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def update_alert(
        self,
        alert_id: int,
        status: str | None = None,
        severity: str | None = None,
        title: str | None = None,
        message: str | None = None,
        leak_event_id: int | None = None,
        acknowledged_by: str | None = None,
        notes: str | None = None,
    ) -> bool:
        sets: list[str] = []
        params: list[Any] = []
        now = utc_now_iso()
        if status is not None:
            sets.append("status = ?")
            params.append(status)
            if status == "acknowledged":
                sets.append("acknowledged_at = COALESCE(acknowledged_at, ?)")
                params.append(now)
            elif status == "resolved":
                sets.append("resolved_at = ?")
                params.append(now)
            elif status == "open":
                sets.append("resolved_at = NULL")
        if severity is not None:
            sets.append("severity = ?")
            params.append(severity)
        if title is not None:
            sets.append("title = ?")
            params.append(title)
        if message is not None:
            sets.append("message = ?")
            params.append(message)
        if leak_event_id is not None:
            sets.append("leak_event_id = ?")
            params.append(leak_event_id)
        if acknowledged_by is not None:
            sets.append("acknowledged_by = ?")
            params.append(acknowledged_by)
        if notes is not None:
            sets.append("notes = ?")
            params.append(notes)
        if not sets:
            return False
        params.append(alert_id)
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                f"UPDATE alerts SET {', '.join(sets)} WHERE id = ?", params
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Maintenance tickets
    # ------------------------------------------------------------------
    def _next_ticket_code(self, conn) -> str:
        row = conn.execute("SELECT COALESCE(MAX(id), 0) FROM maintenance_tickets").fetchone()
        return f"HX-{int(row[0]) + 1001}"

    def create_ticket(
        self,
        title: str,
        description: str = "",
        road_id: int | None = None,
        leak_event_id: int | None = None,
        alert_id: int | None = None,
        priority: str = "medium",
        status: str = "open",
        assigned_to: str = "Unassigned",
    ) -> int:
        now = utc_now_iso()
        with transaction(self.db_path) as conn:
            code = self._next_ticket_code(conn)
            cur = conn.execute(
                """
                INSERT INTO maintenance_tickets (
                    ticket_code, road_id, leak_event_id, alert_id,
                    title, description, priority, status, assigned_to, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    code,
                    road_id,
                    leak_event_id,
                    alert_id,
                    title.strip(),
                    description.strip(),
                    priority,
                    status,
                    assigned_to.strip() or "Unassigned",
                    now,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def list_tickets(
        self, status: str | None = None, road_id: int | None = None
    ) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            sql = """
                SELECT t.*, r.code AS road_code, r.name AS road_name
                FROM maintenance_tickets t
                LEFT JOIN roads r ON r.id = t.road_id
                WHERE 1=1
            """
            params: list[Any] = []
            if status:
                sql += " AND t.status = ?"
                params.append(status)
            if road_id is not None:
                sql += " AND t.road_id = ?"
                params.append(road_id)
            sql += " ORDER BY t.updated_at DESC, t.id DESC"
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def update_ticket(self, ticket_id: int, **fields: Any) -> bool:
        allowed = {"title", "description", "priority", "status", "assigned_to", "resolution_notes"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return False
        now = utc_now_iso()
        updates["updated_at"] = now
        if updates.get("status") == "completed":
            updates["completed_at"] = now
        clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [ticket_id]
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                f"UPDATE maintenance_tickets SET {clause} WHERE id = ?", params
            )
            return cur.rowcount > 0

    def delete_ticket(self, ticket_id: int) -> bool:
        with transaction(self.db_path) as conn:
            cur = conn.execute(
                "DELETE FROM maintenance_tickets WHERE id = ?", (ticket_id,)
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Reset utility (for demo reset in Settings UI)
    # ------------------------------------------------------------------
    def clear_all_data(self) -> None:
        with transaction(self.db_path) as conn:
            for table in (
                "maintenance_tickets",
                "alerts",
                "leak_events",
                "sensor_readings",
                "sensors",
                "buildings",
                "roads",
                "system_settings",
            ):
                conn.execute(f"DELETE FROM {table}")
            conn.execute("DELETE FROM sqlite_sequence")

