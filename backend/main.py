"""
FastAPI Backend for ERS Digital Twin
Streamlit UI -> (API calls) FastAPI -> ERS Environment (AI) <-> Vehicle Agents -> DB
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import pandas as pd
import os
from pathlib import Path

from ers_environment import ERSEnvironment, ERSConfig, AllocationStrategy
from vehicle import Vehicle, VehicleType
from road_segment import RoadSegment
from database import ERSDatabase

app = FastAPI(title="ERS Digital Twin API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global simulation state
ers: Optional[ERSEnvironment] = None
db = ERSDatabase("ers_simulation.db")
current_run_id: Optional[int] = None


# === Pydantic models ===

class VehicleCreate(BaseModel):
    vehicle_id: str
    vehicle_type: str = "4_wheeler"
    battery_capacity: float = 50.0
    battery_percent: float = 50.0
    max_charging_power: float = 50.0


class SimulationConfig(BaseModel):
    max_grid_power_kw: float = 500.0
    allocation_strategy: str = "hybrid_ai"
    time_step_minutes: float = 1.0


class SingleVehicleStart(BaseModel):
    """Start simulation with a single user-selected vehicle."""
    vehicle_type: str = "4_wheeler"  # 2_wheeler | 3_wheeler | 4_wheeler
    battery_percent: float = 50.0     # User input 0-100


# === Lifecycle ===

def _ensure_ers():
    if ers is None:
        raise HTTPException(status_code=400, detail="Simulation not started. POST /simulation/start first.")


def _safe_state():
    """Return empty state when no simulation, for frontend compatibility."""
    if ers is None:
        return {
            "run_id": None,
            "step": 0,
            "vehicle_states": {},
            "allocation": {},
            "grid_load_kw": 0,
            "max_grid_power_kw": 500,
            "grid_utilization": 0,
            "road_segments": {},
        }


# === Endpoints ===

@app.get("/")
def root():
    return {"service": "ERS Digital Twin API", "status": "ok"}


def _load_vehicles_from_csv() -> List[Vehicle]:
    """Load vehicles from CSV file."""
    csv_path = Path(__file__).parent.parent / "data" / "vehicle_specifications.csv"
    if not csv_path.exists():
        return []
    
    df = pd.read_csv(csv_path)
    vehicles = []
    for _, row in df.iterrows():
        vehicle = Vehicle(
            vehicle_id=row["vehicle_id"],
            vehicle_type=VehicleType(row["vehicle_type"]),
            battery_capacity=float(row["battery_capacity"]),
            battery_percent=float(row["battery_percent"]),
            max_charging_power=float(row["max_charging_power"]),
            model_name=str(row.get("model_name", "")),
            color=str(row.get("color", "")),
            length_m=float(row.get("length_m", 4.5)),
            width_m=float(row.get("width_m", 1.8)),
            height_m=float(row.get("height_m", 1.5)),
            weight_kg=float(row.get("weight_kg", 1500.0)),
            efficiency_kwh_per_100km=float(row.get("efficiency_kwh_per_100km", 15.0)),
        )
        vehicles.append(vehicle)
    return vehicles


def _get_vehicle_spec_for_type(vehicle_type: str) -> Optional[dict]:
    """Get first vehicle spec from CSV for given type (2_wheeler, 3_wheeler, 4_wheeler)."""
    csv_path = Path(__file__).parent.parent / "data" / "vehicle_specifications.csv"
    if not csv_path.exists():
        return None
    df = pd.read_csv(csv_path)
    subset = df[df["vehicle_type"] == vehicle_type]
    if subset.empty:
        return None
    row = subset.iloc[0]
    return {
        "vehicle_id": f"sim_{vehicle_type}_{row['vehicle_id']}",
        "vehicle_type": vehicle_type,
        "battery_capacity": float(row["battery_capacity"]),
        "max_charging_power": float(row["max_charging_power"]),
        "model_name": str(row.get("model_name", "")),
        "color": str(row.get("color", "")),
        "length_m": float(row.get("length_m", 4.5)),
        "width_m": float(row.get("width_m", 1.8)),
        "height_m": float(row.get("height_m", 1.5)),
        "weight_kg": float(row.get("weight_kg", 1500.0)),
        "efficiency_kwh_per_100km": float(row.get("efficiency_kwh_per_100km", 15.0)),
    }


def _load_road_segments_from_csv() -> List[RoadSegment]:
    """Load road segments from CSV file."""
    csv_path = Path(__file__).parent.parent / "data" / "road_grid_segments.csv"
    if not csv_path.exists():
        return []
    
    df = pd.read_csv(csv_path)
    segments = []
    for _, row in df.iterrows():
        segment = RoadSegment(
            segment_id=row["segment_id"],
            road_name=str(row.get("road_name", "")),
            segment_length_m=float(row["segment_length_m"]),
            grid_power_capacity_kw=float(row["grid_power_capacity_kw"]),
            current_load_kw=float(row.get("current_load_kw", 0)),
            segment_type=str(row.get("segment_type", "Conductive_Rail")),
            position_x=float(row.get("position_x", 0)),
            position_y=float(row.get("position_y", 0)),
            position_z=float(row.get("position_z", 0)),
            lanes=int(row.get("lanes", 2)),
            status=str(row.get("status", "Active")),
        )
        segments.append(segment)
    return segments


@app.post("/simulation/start")
def start_simulation(body: Optional[SingleVehicleStart] = None):
    """
    Start simulation. If body is provided with vehicle_type and battery_percent,
    starts with a single user-selected vehicle. Otherwise loads all vehicles from CSV.
    """
    global ers, current_run_id
    config = SimulationConfig()
    strategy_map = {
        "urgency_priority": AllocationStrategy.URGENCY_PRIORITY,
        "fair_share": AllocationStrategy.FAIR_SHARE,
        "vehicle_type": AllocationStrategy.VEHICLE_TYPE_PRIORITY,
        "hybrid_ai": AllocationStrategy.HYBRID_AI,
    }
    ers_config = ERSConfig(
        max_grid_power_kw=config.max_grid_power_kw,
        allocation_strategy=strategy_map.get(config.allocation_strategy, AllocationStrategy.HYBRID_AI),
        time_step_minutes=config.time_step_minutes,
    )
    ers = ERSEnvironment(ers_config)

    segments = _load_road_segments_from_csv()
    for seg in segments:
        ers.add_road_segment(seg)

    vehicle_dicts = []

    if body is not None:
        # Single-vehicle mode: one vehicle of chosen type with user battery %
        vehicle_type = body.vehicle_type if body.vehicle_type in ("2_wheeler", "3_wheeler", "4_wheeler") else "4_wheeler"
        battery_percent = max(0.0, min(100.0, body.battery_percent))
        spec = _get_vehicle_spec_for_type(vehicle_type)
        if spec:
            veh = Vehicle(
                vehicle_id=spec["vehicle_id"],
                vehicle_type=VehicleType(vehicle_type),
                battery_capacity=spec["battery_capacity"],
                battery_percent=battery_percent,
                max_charging_power=spec["max_charging_power"],
                model_name=spec.get("model_name", ""),
                color=spec.get("color", ""),
                length_m=spec.get("length_m", 4.5),
                width_m=spec.get("width_m", 1.8),
                height_m=spec.get("height_m", 1.5),
                weight_kg=spec.get("weight_kg", 1500.0),
                efficiency_kwh_per_100km=spec.get("efficiency_kwh_per_100km", 15.0),
            )
            ers.add_vehicle(veh)
            vehicle_dicts.append(veh.to_dict())
        else:
            # Fallback defaults per type
            defaults = {
                "2_wheeler": ("sim_2w", 5.0, 3.0),
                "3_wheeler": ("sim_3w", 15.0, 15.0),
                "4_wheeler": ("sim_4w", 50.0, 50.0),
            }
            vid, cap, max_p = defaults.get(vehicle_type, defaults["4_wheeler"])
            veh = Vehicle(
                vehicle_id=vid,
                vehicle_type=VehicleType(vehicle_type),
                battery_capacity=cap,
                battery_percent=battery_percent,
                max_charging_power=max_p,
            )
            ers.add_vehicle(veh)
            vehicle_dicts.append(veh.to_dict())
    else:
        # Multi-vehicle: load all from CSV
        csv_vehicles = _load_vehicles_from_csv()
        if csv_vehicles:
            for veh in csv_vehicles:
                ers.add_vehicle(veh)
                vehicle_dicts.append(veh.to_dict())
        if not vehicle_dicts:
            for v in [
                VehicleCreate(vehicle_id="v2_1", vehicle_type="2_wheeler", battery_capacity=5, battery_percent=30, max_charging_power=3),
                VehicleCreate(vehicle_id="v3_1", vehicle_type="3_wheeler", battery_capacity=15, battery_percent=45, max_charging_power=15),
                VehicleCreate(vehicle_id="v4_1", vehicle_type="4_wheeler", battery_capacity=50, battery_percent=25, max_charging_power=50),
            ]:
                veh = Vehicle(
                    vehicle_id=v.vehicle_id,
                    vehicle_type=VehicleType(v.vehicle_type),
                    battery_capacity=v.battery_capacity,
                    battery_percent=v.battery_percent,
                    max_charging_power=v.max_charging_power,
                )
                ers.add_vehicle(veh)
                vehicle_dicts.append(veh.to_dict())

    current_run_id = db.start_run(
        max_grid_power=config.max_grid_power_kw,
        config={"allocation_strategy": config.allocation_strategy},
        vehicles=vehicle_dicts,
    )

    return {
        "run_id": current_run_id,
        "message": "Simulation started",
        "vehicle_count": len(ers.vehicles),
        "segment_count": len(ers.road_segments),
        "max_grid_power_kw": config.max_grid_power_kw,
    }


@app.get("/simulation/state")
def get_simulation_state():
    """Get current battery levels, grid load, vehicle states, allocation, road segments."""
    if ers is None:
        return _safe_state()
    states = ers.get_vehicle_states()
    allocation = ers.allocation_history[-1] if ers.allocation_history else {}
    grid_load = sum(allocation.values())
    return {
        "run_id": current_run_id,
        "step": ers.current_step,
        "vehicle_states": states,
        "allocation": allocation,
        "grid_load_kw": grid_load,
        "max_grid_power_kw": ers.config.max_grid_power_kw,
        "grid_utilization": grid_load / ers.config.max_grid_power_kw if ers.config.max_grid_power_kw > 0 else 0,
        "road_segments": ers.get_road_segments(),
    }


@app.get("/vehicles/{vehicle_id}/segment-info")
def get_vehicle_segment_info(vehicle_id: str):
    """Get detailed grid power info for a vehicle's current road segment."""
    _ensure_ers()
    info = ers.get_vehicle_segment_info(vehicle_id)
    if info is None:
        raise HTTPException(status_code=404, detail="Vehicle or segment not found")
    return info


@app.get("/road-segments")
def get_road_segments():
    """Get all road segments with their current load and capacity."""
    _ensure_ers()
    return {"segments": ers.get_road_segments()}


@app.post("/simulation/step")
def simulation_step():
    """Advance simulation by one time step."""
    _ensure_ers()
    step_data = ers.step()
    db.record_step(current_run_id, step_data)
    return step_data


@app.post("/simulation/steps/{n}")
def simulation_steps(n: int):
    """Advance simulation by n steps."""
    _ensure_ers()
    results = []
    for _ in range(min(n, 100)):  # Cap at 100
        step_data = ers.step()
        db.record_step(current_run_id, step_data)
        results.append(step_data)
    return {"steps_executed": len(results), "latest": results[-1] if results else None}


@app.post("/vehicles/add")
def add_vehicle(vehicle: VehicleCreate):
    """Add a vehicle to the simulation."""
    _ensure_ers()
    v = Vehicle(
        vehicle_id=vehicle.vehicle_id,
        vehicle_type=VehicleType(vehicle.vehicle_type),
        battery_capacity=vehicle.battery_capacity,
        battery_percent=vehicle.battery_percent,
        max_charging_power=vehicle.max_charging_power,
    )
    ers.add_vehicle(v)
    return {"message": f"Vehicle {vehicle.vehicle_id} added", "vehicle": v.to_dict()}


# === Database / Replay ===

@app.get("/runs")
def list_runs(limit: int = 20):
    """List simulation runs for replay."""
    return {"runs": db.list_runs(limit)}


@app.get("/runs/{run_id}")
def get_run(run_id: int):
    """Get run metadata."""
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/runs/{run_id}/steps")
def get_run_steps(run_id: int, limit: int = 100):
    """Get time steps for replay/analysis."""
    steps = db.get_steps(run_id, limit)
    return {"run_id": run_id, "steps": steps}


# === Run ===

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
