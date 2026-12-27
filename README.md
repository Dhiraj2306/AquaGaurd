# Hydronex — Water Leakage Detection & Management System

**Hydronex** is a scalable, software-based water leakage detection and management platform built with **Python**, **Streamlit**, and **SQLite**. It monitors municipal water distribution across multiple roads using virtual flow sensor networks and real-time mass balance analysis.

---

## Core Architecture

The application follows a clean three-layer modular architecture:

```
AquaGuard/
├── frontend/                  # Streamlit presentation layer
│   ├── app.py                 # Entry point, routing & navigation
│   ├── dashboard.py           # Live KPIs, road balance & alerts overview
│   ├── network_view.py        # Interactive topology graph & Sankey flow diagram
│   ├── simulation_ui.py       # Auto simulation, leak injector & manual override
│   ├── alerts_ui.py           # Alert triage, acknowledge/resolve & escalation
│   ├── analytics_ui.py        # Historical trends, NRW %, road ranking & CSV export
│   ├── management_ui.py       # Dynamic road/building/sensor expansion & maintenance
│   └── components.py          # Reusable UI cards, CSS theme & badges
│
├── backend/                   # Domain, detection & simulation engine
│   ├── config.py              # Defaults, thresholds, severity & styling constants
│   ├── network_model.py       # Topology dataclasses & dynamic layout coordinates
│   ├── network_manager.py     # Runtime expansion (auto-provisions virtual sensors)
│   ├── simulator.py           # Diurnal demand, noise, leak & fault simulation
│   ├── leakage_detector.py    # Topology-agnostic mass balance detection algorithm
│   ├── monitoring.py          # End-to-end monitoring cycle orchestrator
│   ├── alert_manager.py       # Deduplicated alert lifecycle & ticket escalation
│   └── analytics.py           # KPI computation, time-series aggregation & exports
│
├── database/                  # SQLite persistence layer
│   ├── db.py                  # Connection factory, PRAGMAs & schema bootstrap
│   ├── schema.sql             # Normalized schema with foreign keys & indexes
│   ├── repository.py          # Data access object (CRUD + historical queries)
│   ├── seed.py                # Idempotent initial network & telemetry seeder
│   └── aquaguard.db           # SQLite database file (created/updated on startup)
│
├── tests/                     # Automated unit & integration tests
│   ├── test_detection.py
│   ├── test_simulator.py
│   ├── test_network.py
│   └── test_database.py
│
├── .streamlit/config.toml     # Custom Hydronex theme configuration
├── run.py                     # One-command database init + Streamlit launcher
├── requirements.txt           # Python dependencies
└── .gitignore
```

---

## Initial Network Topology

The default seeded network models a common water distribution header feeding:

- **3 Roads**: Main Avenue (`R1`), Park Street (`R2`), Lakeview Road (`R3`)
- **15 Buildings**: 5 buildings per road (residential, commercial, institutional, hospital, school, etc.)
- **21 Virtual Flow Sensors**:2/

.
  - **3 Road Inlet Sensors** (`S-R1-IN`, `S-R2-IN`, `S-R3-IN`)
  - **15 Building Supply Sensors** (`S-R1-B1`..`S-R3-B5`)
  - **3 Road End-Outlet Sensors** (`S-R1-OUT`, `S-R2-OUT`, `S-R3-OUT`)

---

## Mass Balance Detection Algorithm

For every active road $r$, Hydronex computes:

$$\text{Imbalance}_r = Q_{\text{inlet}, r} - \left( \sum_{b \in r} Q_{b} + Q_{\text{outlet}, r} \right)$$

$$\text{Loss \%}_r = \frac{\text{Imbalance}_r}{Q_{\text{inlet}, r}} \times 100$$

Deviations beyond configurable noise tolerance and percentage thresholds classify each road as:

- **Normal** — within expected tolerance
- **Minor Leak** — low sustained loss above minor threshold
- **Moderate Leak** — significant loss requiring inspection
- **Critical Leak** — severe loss / suspected main-line burst
- **Sensor Anomaly** — negative imbalance indicating possible sensor drift or backflow

Because the detector dynamically reads the topology from SQLite via `NetworkTopology` (`backend/network_model.py`), **adding new roads, buildings, or sensors requires zero changes to the core detection algorithm**.

---

## Features

### 1. Operations Dashboard
- **Live System KPIs**: Total inlet flow, total building supply, end-outlet flow, net water loss (`L/min`, `%`, and projected `L/day`), and open alert/ticket counts.
- **Status Banner**: Color-coded network health banner showing worst active severity, suspected road codes, and last telemetry timestamp.
- **Quick Controls**: One-click **Run Monitoring Cycle**, target-road selector, **Inject Test Leak (20 L/min)** button, and view refresh.
- **Flow & Mass Balance Trend**: Dual-axis Plotly chart tracking total inlet, combined supply + outlet, and water loss over the latest 48 batches.
- **Per-Road Status Cards & Breakdown Table**: Real-time inlet, building supply, outlet, imbalance, loss %, detection confidence, and severity badge per road.
- **Recent Active Alerts Feed**: Quick summary of the latest open and acknowledged alerts.

### 2. Interactive Network Map & Flow Visualization
- **Dynamic Topology Schematic**: Interactive Plotly node-and-edge graph connecting the Main Supply Reservoir → Road Inlet Meters → Branch Junctions → Building Meters → End-Outlet Meters, automatically scaling to any number of roads and buildings.
- **Status-Coded Pipes & Hover Tooltips**: Edges and nodes are color-coded by live severity with tooltips showing sensor codes, flow rates (`L/min`), road imbalance, and status.
- **Flow Sankey Diagram**: Visualizes water distribution from the main reservoir to each road and out to building consumption, end-outlet flow, and suspected leakage/loss.
- **Road Inspector**: Select any road to inspect pipe specs (length, diameter, material), suspected leak zone, confidence score, projected daily loss, and building-level meter readings.
- **Live Sensor Readings Table**: Searchable table of all virtual sensors with type, flow rate, noise `σ`, calibration offset, and status.

### 3. Sensor Simulation Studio
- **Automatic & Batch Simulation**: Diurnal water demand curve (morning/evening peaks and overnight drop), adjustable hour of day, sensor noise multiplier, configurable end-outlet ratio, multi-step batch execution, and optional automatic alert generation.
- **Continuous Live Monitoring**: Toggle auto-tick live simulation at a configurable refresh interval (`2–15s`).
- **Multi-Road Leak Injection**: Select one or more roads and inject positive leaks (water loss) or negative imbalances (sensor drift) from `-20` to `+50 L/min`.
- **Manual Sensor Override**: Adjust individual inlet, building, and outlet flow meters with a **live mass balance preview** before committing readings to the database and detector.
- **Scenario Presets**: One-click presets including *Normal Operation*, *Slow Seepage (R2)*, *Moderate Leak (R1)*, *Pipe Burst (R3)*, *Multi-Road Leakage*, and *Sensor Calibration Drift*.

### 4. Mass Balance Leakage Detection Engine
- **Topology-Agnostic Analysis**: Evaluates every active road from SQLite with zero hardcoded road, building, or sensor counts.
- **Multi-Level Severity Classification**: Categorizes deviations into `Normal`, `Minor Leak`, `Moderate Leak`, `Critical Leak`, and `Sensor Anomaly` (negative imbalance / calibration drift or backflow).
- **Confidence Scoring & Impact Estimates**: Computes signal-to-noise detection confidence (adjusted when fault sensors are present) and projected daily water loss (`L/day`).
- **Configurable Thresholds**: All tolerances, `L/min` and `%` thresholds, water cost per kL, and default outlet ratio are editable at runtime and persisted in SQLite.

### 5. Leakage Alerts Center
- **Summary KPIs & Filters**: Track open, acknowledged, active critical, and resolved alerts; filter by status, severity, and road.
- **Deduplicated Alert Generation**: Prevents alert spam during continuous monitoring by updating existing open/acknowledged alerts for the same road (and escalating severity when loss worsens).
- **Full Triage Workflow**: Add optional notes, **Acknowledge**, **Mark Resolved**, or **Reopen** alerts.
- **One-Click Maintenance Escalation**: Convert any open or acknowledged alert directly into a prioritized maintenance ticket linked to the road, leak event, and alert.

### 6. Historical Analytics & Reporting
- **Time-Window & Road Filtering**: Analyze the last 24 hours, 48 hours, 7 days, or all history, across all roads or a single road, with configurable batch limits.
- **Executive Analytics KPIs**: Estimated volume supplied (`kL`), estimated water lost (`kL`), Non-Revenue Water (**NRW %**), estimated financial impact (`$` based on configurable cost per kL), and leak event counts.
- **Interactive Charts**: Mass balance time-series area/line chart, road-wise average vs. peak loss bar chart, diurnal demand profile (hours `0–23`), and leak events by severity donut chart.
- **Road Performance Summary & Event Log**: Side-by-side road metrics and recent leak event history.
- **CSV Exports**: One-click download for **Mass Balance Time Series**, **Leak Events Log**, and **Maintenance Tickets**.

### 7. Dynamic Network Expansion & Maintenance Management
- **Roads Management**: View pipe metadata, add new roads (automatically provisioning inlet, outlet, and optional initial building sensors), change status (`active` / `maintenance` / `inactive`), or remove roads with cascading cleanup.
- **Buildings Management**: View/add buildings on any road (auto-provisioning a supply flow sensor), update base demand or status, or delete buildings.
- **Sensors Management**: Monitor all sensors, adjust status (`active` / `fault` / `inactive`), noise `σ`, and calibration offset, or register custom/IoT-ready sensors.
- **Maintenance Tickets**: Create tickets, assign owners, set priorities (`low` / `medium` / `high` / `critical`), track status (`open` → `in_progress` → `completed` / `cancelled`), and record resolution notes.
- **Detection Settings & Demo Reset**: Tune all mass balance thresholds and cost parameters live, or reset and re-seed the SQLite database back to the initial 3 roads, 15 buildings, 21 sensors, and 48-hour demo dataset.

### 8. Persistence, Launcher & Testing
- **Normalized SQLite Storage**: Foreign-key enforced schema with WAL mode, indexes, transaction context managers, and idempotent seeding (`database/aquaguard.db`).
- **One-Command Launcher**: `run.py` auto-initializes/seeds the database and launches Streamlit.
- **Clean White & Blue Theme**: Styled light-mode enterprise UI with royal-blue brand header, grouped sidebar navigation, KPI cards, status banners, badges, and matching Plotly charts configured via `.streamlit/config.toml` and `frontend/components.py`.
- **Automated Test Suite**: 17 unit and integration tests covering database CRUD/cascades, dynamic network expansion, simulation mass conservation, multi-road detection, and alert deduplication.

---

## Quick Start

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run Hydronex**:
   ```bash
   python run.py
   ```
   Or directly with Streamlit (the app auto-seeds `database/aquaguard.db` if empty):
   ```bash
   streamlit run frontend/app.py
   ```

3. **Run tests**:
   ```bash
   python -m unittest discover -s tests -v
   ```
   Or with pytest:
   ```bash
   pytest -v
   ```

---

## Future IoT Integration

The virtual sensor interface is decoupled from detection and persistence via `sensor_code` and batch readings (`{sensor_code: flow_rate_lpm}`). Replacing or supplementing `backend/simulator.py` with an MQTT / REST / Modbus ingestion adapter enables seamless transition to physical IoT flow meters in smart-city infrastructure.

