"""
SQLite database layer for ERS Digital Twin
Records each time step and enables replay/analysis.
"""

import sqlite3
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class ERSDatabase:
    """SQLite backend for simulation state, time steps, and replay."""
    
    def __init__(self, db_path: str = "ers_simulation.db"):
        self.db_path = Path(db_path)
        self._init_schema()
    
    def _get_conn(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))
    
    def _init_schema(self):
        """Create tables for simulation runs and time steps."""
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS simulation_runs (
                    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    max_grid_power REAL NOT NULL,
                    config_json TEXT,
                    total_steps INTEGER DEFAULT 0
                );
                
                CREATE TABLE IF NOT EXISTS time_steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    step_number INTEGER NOT NULL,
                    vehicle_states_json TEXT NOT NULL,
                    allocation_json TEXT NOT NULL,
                    grid_load_kw REAL NOT NULL,
                    grid_utilization REAL NOT NULL,
                    road_segments_json TEXT,
                    recorded_at TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES simulation_runs(run_id)
                );
                
                CREATE TABLE IF NOT EXISTS vehicles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id INTEGER NOT NULL,
                    vehicle_id TEXT NOT NULL,
                    vehicle_type TEXT NOT NULL,
                    battery_capacity REAL NOT NULL,
                    initial_battery_percent REAL NOT NULL,
                    max_charging_power REAL NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES simulation_runs(run_id)
                );
                
                CREATE INDEX IF NOT EXISTS idx_time_steps_run ON time_steps(run_id);
                CREATE INDEX IF NOT EXISTS idx_time_steps_step ON time_steps(run_id, step_number);
            """)
    
    def start_run(self, max_grid_power: float, config: dict = None, vehicles: List[dict] = None) -> int:
        """Start a new simulation run, return run_id."""
        with self._get_conn() as conn:
            cursor = conn.execute(
                "INSERT INTO simulation_runs (started_at, max_grid_power, config_json) VALUES (?, ?, ?)",
                (datetime.utcnow().isoformat(), max_grid_power, json.dumps(config or {}))
            )
            run_id = cursor.lastrowid
            
            if vehicles:
                for v in vehicles:
                    conn.execute(
                        """INSERT INTO vehicles (run_id, vehicle_id, vehicle_type, battery_capacity, 
                           initial_battery_percent, max_charging_power) VALUES (?, ?, ?, ?, ?, ?)""",
                        (run_id, v.get("vehicle_id"), v.get("vehicle_type", "4_wheeler"),
                         v.get("battery_capacity", 50), v.get("battery_percent", 50),
                         v.get("max_charging_power", 50))
                    )
            conn.commit()
        return run_id
    
    def record_step(self, run_id: int, step_data: Dict[str, Any]):
        """Record a single time step."""
        with self._get_conn() as conn:
            conn.execute(
                """INSERT INTO time_steps (run_id, step_number, vehicle_states_json, allocation_json, 
                   grid_load_kw, grid_utilization, road_segments_json, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    step_data["step"],
                    json.dumps(step_data.get("vehicle_states", {})),
                    json.dumps(step_data.get("allocation", {})),
                    step_data.get("grid_load_kw", 0),
                    step_data.get("grid_utilization", 0),
                    json.dumps(step_data.get("road_segments", {})),
                    datetime.utcnow().isoformat()
                )
            )
            conn.execute(
                "UPDATE simulation_runs SET total_steps = ? WHERE run_id = ?",
                (step_data["step"], run_id)
            )
            conn.commit()
    
    def get_run(self, run_id: int) -> Optional[Dict]:
        """Get simulation run metadata."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT run_id, started_at, max_grid_power, config_json, total_steps FROM simulation_runs WHERE run_id = ?",
                (run_id,)
            ).fetchone()
        if not row:
            return None
        return {
            "run_id": row[0],
            "started_at": row[1],
            "max_grid_power": row[2],
            "config": json.loads(row[3]) if row[3] else {},
            "total_steps": row[4],
        }
    
    def get_steps(self, run_id: int, limit: int = 100) -> List[Dict]:
        """Get time steps for a run (for replay/analysis)."""
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT step_number, vehicle_states_json, allocation_json, grid_load_kw, 
                   grid_utilization, road_segments_json, recorded_at FROM time_steps 
                   WHERE run_id = ? ORDER BY step_number DESC LIMIT ?""",
                (run_id, limit)
            ).fetchall()
        return [
            {
                "step": r[0],
                "vehicle_states": json.loads(r[1]),
                "allocation": json.loads(r[2]),
                "grid_load_kw": r[3],
                "grid_utilization": r[4],
                "road_segments": json.loads(r[5]) if r[5] else {},
                "recorded_at": r[6],
            }
            for r in reversed(rows)
        ]
    
    def get_latest_run_id(self) -> Optional[int]:
        """Get the most recent run ID."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT run_id FROM simulation_runs ORDER BY run_id DESC LIMIT 1"
            ).fetchone()
        return row[0] if row else None
    
    def list_runs(self, limit: int = 20) -> List[Dict]:
        """List recent simulation runs for replay selection."""
        with self._get_conn() as conn:
            rows = conn.execute(
                """SELECT run_id, started_at, max_grid_power, total_steps 
                   FROM simulation_runs ORDER BY run_id DESC LIMIT ?""",
                (limit,)
            ).fetchall()
        return [
            {"run_id": r[0], "started_at": r[1], "max_grid_power": r[2], "total_steps": r[3]}
            for r in rows
        ]
