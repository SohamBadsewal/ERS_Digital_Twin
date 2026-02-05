# ERS Digital Twin Prototype

Electric Road System (ERS) digital twin with AI-driven power allocation, vehicle agents, and real-time visualization.

## Architecture

```
Streamlit UI  →  (API calls)  →  FastAPI Backend  →  ERS Environment (AI logic)
                                       ↓                        ↔
                                  SQLite DB              Vehicle Agents
                                       ↑                        ↓
                                  Simulation State  ←  Power Allocation
```

## Features

- **ERS Environment**: Max grid power, AI allocation rules (urgency-priority, fair-share, hybrid)
- **Road Segments**: Detailed road infrastructure with grid power capacity, segment types (Conductive Rail, Inductive Coil, Overhead Line), and real-time load tracking
- **Vehicle Agents**: 2/3/4 wheelers with comprehensive attributes:
  - Core: `vehicle_id`, `vehicle_type`, `battery_capacity`, `battery_percent`, `max_charging_power`
  - Extended: `model_name`, `color`, dimensions (`length_m`, `width_m`, `height_m`), `weight_kg`, `efficiency_kwh_per_100km`
  - Position: `position_x`, `position_y`, `position_z`, `current_segment_id`, `speed_kmh`
- **Simulation Loop** (per time step):
  1. ERS reads vehicle states
  2. ERS allocates power (AI with segment-aware optimization)
  3. Vehicles update battery and move along road segments
  4. Road segment loads updated
  5. Log to SQLite
- **FastAPI Backend**: 
  - `/simulation/state` - Current battery levels, grid load, allocation, road segments
  - `/simulation/step` - Advance one time step
  - `/vehicles/{id}/segment-info` - Detailed grid power info for vehicle's segment
  - `/road-segments` - All road segments with current load
  - `/runs` - List simulation runs for replay
- **Streamlit Dashboard**: 
  - Vehicle cards with detailed specs from CSV
  - Battery percentage bars with color coding
  - Power allocation graphs
  - Grid capacity meter
  - **3D Road System Visualization** - Interactive 3D view of vehicles on road segments
  - Road segment information with utilization metrics
  - Replay & analysis with battery level trends
- **CSV Data Integration**: 
  - `data/vehicle_specifications.csv` - Vehicle models and specifications
  - `data/road_grid_segments.csv` - Road infrastructure and grid segments
- **SQLite Database**: Time-step recording with vehicle states, allocations, and road segment data for replay/analysis

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Start the backend (from project root)

```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0
```

### 3. Start the dashboard

```bash
cd frontend
streamlit run dashboard.py
```

### 4. Use the dashboard

1. Click **Start Simulation** in the sidebar
2. View vehicle cards, battery bars, grid meter
3. Click **Advance 1 Step** or **Advance N Steps** to run simulation
4. Use **Replay & Analysis** to inspect past runs

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/simulation/start` | Start simulation with optional config/vehicles |
| GET | `/simulation/state` | Current battery levels, grid load, allocation |
| POST | `/simulation/step` | Advance one time step |
| POST | `/simulation/steps/{n}` | Advance n steps |
| POST | `/vehicles/add` | Add vehicle |
| GET | `/runs` | List simulation runs |
| GET | `/runs/{id}/steps` | Get steps for replay |

## Project Structure

```
ERS_PROTOTYPE/
├── backend/
│   ├── main.py              # FastAPI app with CSV loading
│   ├── ers_environment.py    # ERS class, AI allocation, road segments
│   ├── vehicle.py            # Vehicle agents with extended attributes
│   ├── road_segment.py       # Road segment infrastructure
│   └── database.py           # SQLite with road segment storage
├── frontend/
│   └── dashboard.py           # Streamlit UI with 3D visualization
├── data/
│   ├── vehicle_specifications.csv  # Vehicle dataset
│   └── road_grid_segments.csv      # Road infrastructure dataset
├── requirements.txt
└── README.md
```

## AI Allocation Logic

The enhanced hybrid AI strategy combines:
- **Urgency Scoring**: Lower battery → higher priority (weighted by vehicle type)
- **Vehicle Type Weight**: 4-wheeler (1.0) ≥ 3-wheeler (0.9) ≥ 2-wheeler (0.8)
- **Fair Share**: Proportional allocation within grid limit
- **Segment-Aware Allocation**: Considers individual road segment capacity constraints
- **Dynamic Load Balancing**: Distributes power across segments while respecting global grid limit

### Power Allocation Flow:
1. Vehicles request power based on battery level and urgency
2. AI computes urgency scores considering battery % and vehicle type
3. Allocation respects both global grid limit and individual segment capacities
4. Vehicles receive allocated power and update battery state
5. Road segment loads updated for visualization and analysis
