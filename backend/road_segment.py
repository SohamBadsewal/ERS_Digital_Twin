"""
Road Grid Segment for ERS Digital Twin
Represents a segment of the road with grid power capacity and charging infrastructure.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class RoadSegment:
    """Represents a road segment with grid power infrastructure."""
    
    segment_id: str
    road_name: str
    segment_length_m: float
    grid_power_capacity_kw: float
    current_load_kw: float = 0.0
    segment_type: str = "Conductive_Rail"  # Conductive_Rail, Inductive_Coil, Overhead_Line
    position_x: float = 0.0
    position_y: float = 0.0
    position_z: float = 0.0
    lanes: int = 2
    status: str = "Active"
    
    def get_available_power(self) -> float:
        """Get available power capacity for this segment."""
        return max(0, self.grid_power_capacity_kw - self.current_load_kw)
    
    def add_load(self, power_kw: float):
        """Add load to this segment."""
        self.current_load_kw = min(self.grid_power_capacity_kw, self.current_load_kw + power_kw)
    
    def remove_load(self, power_kw: float):
        """Remove load from this segment."""
        self.current_load_kw = max(0, self.current_load_kw - power_kw)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API/DB serialization."""
        return {
            "segment_id": self.segment_id,
            "road_name": self.road_name,
            "segment_length_m": self.segment_length_m,
            "grid_power_capacity_kw": self.grid_power_capacity_kw,
            "current_load_kw": round(self.current_load_kw, 2),
            "segment_type": self.segment_type,
            "position_x": self.position_x,
            "position_y": self.position_y,
            "position_z": self.position_z,
            "lanes": self.lanes,
            "status": self.status,
            "available_power_kw": round(self.get_available_power(), 2),
            "utilization": round(self.current_load_kw / self.grid_power_capacity_kw * 100, 2) if self.grid_power_capacity_kw > 0 else 0,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "RoadSegment":
        """Create RoadSegment from dictionary."""
        return cls(
            segment_id=data["segment_id"],
            road_name=data.get("road_name", ""),
            segment_length_m=float(data.get("segment_length_m", 100)),
            grid_power_capacity_kw=float(data.get("grid_power_capacity_kw", 100)),
            current_load_kw=float(data.get("current_load_kw", 0)),
            segment_type=data.get("segment_type", "Conductive_Rail"),
            position_x=float(data.get("position_x", 0)),
            position_y=float(data.get("position_y", 0)),
            position_z=float(data.get("position_z", 0)),
            lanes=int(data.get("lanes", 2)),
            status=data.get("status", "Active"),
        )
