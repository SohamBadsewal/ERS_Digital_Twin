"""
Vehicle Agent for Electric Road System (ERS) Digital Twin
Each vehicle can request power, receive allocated power, and update battery per time step.
"""

from dataclasses import dataclass, field
from typing import Literal
from enum import Enum


class VehicleType(str, Enum):
    TWO_WHEELER = "2_wheeler"
    THREE_WHEELER = "3_wheeler"
    FOUR_WHEELER = "4_wheeler"


@dataclass
class Vehicle:
    """Vehicle agent with battery and charging capabilities."""
    
    vehicle_id: str
    vehicle_type: VehicleType
    battery_capacity: float  # kWh
    battery_percent: float  # 0-100
    max_charging_power: float  # kW
    # Additional attributes from CSV
    model_name: str = ""
    color: str = ""
    length_m: float = 4.5
    width_m: float = 1.8
    height_m: float = 1.5
    weight_kg: float = 1500.0
    efficiency_kwh_per_100km: float = 15.0
    # Position and road segment
    position_x: float = 0.0
    position_y: float = 0.0
    position_z: float = 0.0
    current_segment_id: str = ""
    speed_kmh: float = 60.0
    
    def __post_init__(self):
        self.battery_percent = max(0, min(100, self.battery_percent))
    
    def request_power(self) -> float:
        """
        Calculate power request based on current state.
        AI-inspired: request more when battery is low (urgency).
        """
        if self.battery_percent >= 95:
            return 0  # Nearly full, no need
        
        # Urgency factor: inverse of battery level (lower battery = higher urgency)
        urgency = (100 - self.battery_percent) / 100
        # Request proportional to urgency, capped at max
        requested = self.max_charging_power * (0.3 + 0.7 * urgency)
        return min(requested, self.max_charging_power)
    
    def receive_power(self, allocated_power: float, time_step_minutes: float = 1.0) -> float:
        """
        Apply allocated power to battery and return actual power used.
        Updates battery_percent in place.
        """
        if allocated_power <= 0 or self.battery_percent >= 100:
            return 0.0
        
        # Energy added = Power * Time (convert minutes to hours)
        hours = time_step_minutes / 60
        energy_added_kwh = allocated_power * hours
        
        # Max energy we can accept (until 100%)
        current_energy = (self.battery_percent / 100) * self.battery_capacity
        max_accept = self.battery_capacity - current_energy
        
        actual_energy = min(energy_added_kwh, max_accept)
        actual_power = actual_energy / hours if hours > 0 else 0
        
        # Update battery
        self.battery_percent = min(100, self.battery_percent + (actual_energy / self.battery_capacity) * 100)
        
        return actual_power
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API/DB serialization."""
        return {
            "vehicle_id": self.vehicle_id,
            "vehicle_type": self.vehicle_type.value,
            "battery_capacity": self.battery_capacity,
            "battery_percent": round(self.battery_percent, 2),
            "max_charging_power": self.max_charging_power,
            "model_name": self.model_name,
            "color": self.color,
            "length_m": self.length_m,
            "width_m": self.width_m,
            "height_m": self.height_m,
            "weight_kg": self.weight_kg,
            "efficiency_kwh_per_100km": self.efficiency_kwh_per_100km,
            "position_x": round(self.position_x, 2),
            "position_y": round(self.position_y, 2),
            "position_z": round(self.position_z, 2),
            "current_segment_id": self.current_segment_id,
            "speed_kmh": round(self.speed_kmh, 2),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Vehicle":
        """Create Vehicle from dictionary."""
        return cls(
            vehicle_id=data["vehicle_id"],
            vehicle_type=VehicleType(data.get("vehicle_type", "4_wheeler")),
            battery_capacity=float(data.get("battery_capacity", 50)),
            battery_percent=float(data.get("battery_percent", 50)),
            max_charging_power=float(data.get("max_charging_power", 50)),
            model_name=data.get("model_name", ""),
            color=data.get("color", ""),
            length_m=float(data.get("length_m", 4.5)),
            width_m=float(data.get("width_m", 1.8)),
            height_m=float(data.get("height_m", 1.5)),
            weight_kg=float(data.get("weight_kg", 1500.0)),
            efficiency_kwh_per_100km=float(data.get("efficiency_kwh_per_100km", 15.0)),
            position_x=float(data.get("position_x", 0.0)),
            position_y=float(data.get("position_y", 0.0)),
            position_z=float(data.get("position_z", 0.0)),
            current_segment_id=data.get("current_segment_id", ""),
            speed_kmh=float(data.get("speed_kmh", 60.0)),
        )
