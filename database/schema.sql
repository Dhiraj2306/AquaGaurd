PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    length_m REAL DEFAULT 500.0,
    diameter_mm REAL DEFAULT 200.0,
    material TEXT DEFAULT 'DI',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'maintenance', 'inactive')),
    x_order INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS buildings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    road_id INTEGER NOT NULL,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    building_type TEXT NOT NULL DEFAULT 'residential',
    base_demand_lpm REAL NOT NULL DEFAULT 12.0 CHECK (base_demand_lpm >= 0),
    occupants INTEGER NOT NULL DEFAULT 25 CHECK (occupants >= 0),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
    sequence_order INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (road_id) REFERENCES roads(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sensors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    sensor_type TEXT NOT NULL CHECK (sensor_type IN ('inlet', 'building', 'outlet')),
    road_id INTEGER NOT NULL,
    building_id INTEGER,
    unit TEXT NOT NULL DEFAULT 'L/min',
    noise_std REAL NOT NULL DEFAULT 0.35 CHECK (noise_std >= 0),
    calibration_offset REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'fault')),
    installed_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (road_id) REFERENCES roads(id) ON DELETE CASCADE,
    FOREIGN KEY (building_id) REFERENCES buildings(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sensor_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    sensor_id INTEGER NOT NULL,
    flow_rate_lpm REAL NOT NULL CHECK (flow_rate_lpm >= 0),
    source TEXT NOT NULL DEFAULT 'auto' CHECK (source IN ('auto', 'manual', 'seed', 'leak_sim')),
    is_injected_leak INTEGER NOT NULL DEFAULT 0 CHECK (is_injected_leak IN (0, 1)),
    FOREIGN KEY (sensor_id) REFERENCES sensors(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS leak_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    road_id INTEGER NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('normal', 'minor', 'moderate', 'critical', 'sensor_anomaly')),
    inlet_flow_lpm REAL NOT NULL,
    consumed_flow_lpm REAL NOT NULL,
    outlet_flow_lpm REAL NOT NULL,
    loss_lpm REAL NOT NULL,
    loss_pct REAL NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'acknowledged', 'investigating', 'resolved')),
    suspected_zone TEXT DEFAULT '',
    description TEXT DEFAULT '',
    resolved_at TEXT,
    notes TEXT DEFAULT '',
    FOREIGN KEY (road_id) REFERENCES roads(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    leak_event_id INTEGER,
    timestamp TEXT NOT NULL,
    road_id INTEGER NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('minor', 'moderate', 'critical', 'sensor_anomaly')),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
    acknowledged_by TEXT,
    acknowledged_at TEXT,
    resolved_at TEXT,
    notes TEXT DEFAULT '',
    FOREIGN KEY (leak_event_id) REFERENCES leak_events(id) ON DELETE SET NULL,
    FOREIGN KEY (road_id) REFERENCES roads(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS maintenance_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_code TEXT NOT NULL UNIQUE,
    road_id INTEGER,
    leak_event_id INTEGER,
    alert_id INTEGER,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'completed', 'cancelled')),
    assigned_to TEXT DEFAULT 'Unassigned',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    completed_at TEXT,
    resolution_notes TEXT DEFAULT '',
    FOREIGN KEY (road_id) REFERENCES roads(id) ON DELETE SET NULL,
    FOREIGN KEY (leak_event_id) REFERENCES leak_events(id) ON DELETE SET NULL,
    FOREIGN KEY (alert_id) REFERENCES alerts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_buildings_road ON buildings(road_id);
CREATE INDEX IF NOT EXISTS idx_sensors_road ON sensors(road_id);
CREATE INDEX IF NOT EXISTS idx_sensors_building ON sensors(building_id);
CREATE INDEX IF NOT EXISTS idx_readings_timestamp ON sensor_readings(timestamp);
CREATE INDEX IF NOT EXISTS idx_readings_batch ON sensor_readings(batch_id);
CREATE INDEX IF NOT EXISTS idx_readings_sensor ON sensor_readings(sensor_id);
CREATE INDEX IF NOT EXISTS idx_leak_events_ts_road ON leak_events(timestamp, road_id);
CREATE INDEX IF NOT EXISTS idx_leak_events_batch ON leak_events(batch_id);
CREATE INDEX IF NOT EXISTS idx_alerts_status_ts ON alerts(status, timestamp);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON maintenance_tickets(status);

