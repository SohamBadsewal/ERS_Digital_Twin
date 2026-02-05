"""
Electric Road System (ERS) Environment - Digital Twin Core
Manages max grid power, power allocation rules, and AI-driven optimization.
Input: vehicle states | Output: power allocation
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import random

from vehicle import Vehicle, VehicleType
from road_segment import RoadSegment


class AllocationStrategy(str, Enum):
    """AI-driven allocation strategies."""
    URGENCY_PRIORITY = "urgency_priority"   # Lower battery gets more
    FAIR_SHARE = "fair_share"               # Proportional fair
    VEHICLE_TYPE_PRIORITY = "vehicle_type"  # 4 > 3 > 2 wheelers
    HYBRID_AI = "hybrid_ai"                 # Combined optimization


@dataclass
class ERSConfig:
    """ERS configuration."""
    max_grid_power_kw: float = 500.0
    allocation_strategy: AllocationStrategy = AllocationStrategy.HYBRID_AI
    time_step_minutes: float = 1.0


class ERSEnvironment:
    """
    ERS Environment: reads vehicle states, allocates power (AI), manages simulation.
    Includes road segments with grid power infrastructure.
    """
    
    def __init__(self, config: ERSConfig = None):
        self.config = config or ERSConfig()
        self.vehicles: Dict[str, Vehicle] = {}
        self.road_segments: Dict[str, RoadSegment] = {}
        self.current_step: int = 0
        self.grid_load_history: List[float] = []
        self.allocation_history: List[Dict[str, float]] = []
    
    def add_vehicle(self, vehicle: Vehicle):
        """Register a vehicle with the ERS."""
        self.vehicles[vehicle.vehicle_id] = vehicle
        # Ensure vehicle has a speed set
        if vehicle.speed_kmh <= 0:
            vehicle.speed_kmh = 60.0  # Default speed
        
        # Assign vehicle to the FIRST road segment (start of ERS road) if not already assigned
        if (not vehicle.current_segment_id or vehicle.current_segment_id == "") and self.road_segments:
            # Get the first segment (lowest position_y) to spawn at start of road
            segments_list = sorted(self.road_segments.values(), key=lambda s: s.position_y)
            if segments_list:
                first_seg = segments_list[0]
                vehicle.current_segment_id = first_seg.segment_id
                # Spawn at the very start of the ERS road (y=0)
                vehicle.position_x = first_seg.position_x
                vehicle.position_y = 0.0  # Start at beginning of road
        elif vehicle.current_segment_id and vehicle.current_segment_id in self.road_segments:
            # Vehicle already has a valid segment - ensure position is set
            seg = self.road_segments[vehicle.current_segment_id]
            if vehicle.position_y == 0.0 and vehicle.position_x == 0.0:
                # Only reset if position is still at origin
                vehicle.position_x = seg.position_x
                vehicle.position_y = 0.0  # Start at beginning of road
    
    def add_road_segment(self, segment: RoadSegment):
        """Register a road segment with the ERS."""
        self.road_segments[segment.segment_id] = segment
    
    def remove_vehicle(self, vehicle_id: str):
        """Remove vehicle from ERS."""
        self.vehicles.pop(vehicle_id, None)
    
    def get_road_segments(self) -> Dict[str, dict]:
        """Get all road segments as dictionaries."""
        return {sid: seg.to_dict() for sid, seg in self.road_segments.items()}
    
    def get_vehicle_segment_info(self, vehicle_id: str) -> Optional[dict]:
        """Get detailed grid power info for vehicle's current segment."""
        if vehicle_id not in self.vehicles:
            return None
        vehicle = self.vehicles[vehicle_id]
        if not vehicle.current_segment_id or vehicle.current_segment_id not in self.road_segments:
            return None
        segment = self.road_segments[vehicle.current_segment_id]
        return {
            "vehicle_id": vehicle_id,
            "segment": segment.to_dict(),
            "distance_to_segment_start": abs(vehicle.position_y - segment.position_y),
            "can_receive_power": segment.status == "Active" and segment.get_available_power() > 0,
        }
    
    def get_vehicle_states(self) -> Dict[str, dict]:
        """Read current vehicle states as dictionaries."""
        return {vid: v.to_dict() for vid, v in self.vehicles.items()}
    
    def _compute_urgency_scores(self, vehicle_states: Dict[str, dict]) -> Dict[str, float]:
        """
        AI: Compute urgency scores (0-1) for each vehicle.
        Lower battery = higher urgency. Vehicle type adds weight.
        """
        type_weights = {
            VehicleType.FOUR_WHEELER.value: 1.0,
            VehicleType.THREE_WHEELER.value: 0.9,
            VehicleType.TWO_WHEELER.value: 0.8,
        }
        scores = {}
        for vid, state in vehicle_states.items():
            battery = state.get("battery_percent", 50)
            vtype = state.get("vehicle_type", "4_wheeler")
            # Urgency = how empty the battery is (inverted)
            base_urgency = (100 - battery) / 100
            scores[vid] = base_urgency * type_weights.get(vtype, 1.0)
        return scores
    
    def _allocate_power_ai(self, requests: Dict[str, float], vehicle_states: Dict[str, dict]) -> Dict[str, float]:
        """
        Enhanced AI-driven power allocation with road segment awareness.
        Prioritizes: urgency, fair share, grid limit, segment capacity.
        """
        max_power = self.config.max_grid_power_kw
        urgency_scores = self._compute_urgency_scores(vehicle_states)
        
        # Calculate segment-based constraints
        segment_loads: Dict[str, float] = {}
        for vid, vehicle in self.vehicles.items():
            if vid in requests and vehicle.current_segment_id:
                seg_id = vehicle.current_segment_id
                if seg_id not in segment_loads:
                    segment_loads[seg_id] = 0.0
        
        # Total requested
        total_requested = sum(requests.values())
        
        if total_requested <= max_power and total_requested > 0:
            # Grid has capacity - allocate based on urgency-weighted fair share
            # Also consider segment capacity
            total_urgency = sum(urgency_scores.values()) or 1
            allocation = {}
            for vid, req in requests.items():
                if vid not in self.vehicles:
                    allocation[vid] = 0.0
                    continue
                
                vehicle = self.vehicles[vid]
                weight = urgency_scores.get(vid, 0.5) / total_urgency
                base_allocation = min(req, weight * total_requested)
                
                # Check segment capacity constraint
                if vehicle.current_segment_id and vehicle.current_segment_id in self.road_segments:
                    segment = self.road_segments[vehicle.current_segment_id]
                    available = segment.get_available_power()
                    # Reserve some capacity for other vehicles on same segment
                    segment_reserve = segment.grid_power_capacity_kw * 0.1
                    available = max(0, available - segment_reserve)
                    base_allocation = min(base_allocation, available)
                
                allocation[vid] = base_allocation
            return allocation
        
        if total_requested <= 0:
            return {vid: 0.0 for vid in requests}
        
        # Grid constrained - allocate proportionally by urgency with segment awareness
        allocation = {}
        total_urgency = sum(urgency_scores.get(vid, 0) for vid in requests) or 1
        
        for vid, req in requests.items():
            if vid not in self.vehicles:
                allocation[vid] = 0.0
                continue
            
            vehicle = self.vehicles[vid]
            urgency = urgency_scores.get(vid, 0.5)
            share = urgency / total_urgency
            allocated = min(req, share * max_power)
            
            # Apply segment capacity constraint
            if vehicle.current_segment_id and vehicle.current_segment_id in self.road_segments:
                segment = self.road_segments[vehicle.current_segment_id]
                available = segment.get_available_power()
                allocated = min(allocated, available)
            
            allocation[vid] = allocated
        
        # Normalize to exact max if we overshoot due to rounding
        total_alloc = sum(allocation.values())
        if total_alloc > max_power:
            factor = max_power / total_alloc
            allocation = {vid: p * factor for vid, p in allocation.items()}
        
        return allocation
    
    def allocate_power(self, vehicle_states: Dict[str, dict] = None) -> Dict[str, float]:
        """
        Main allocation: input vehicle states -> output power allocation.
        If vehicle_states not provided, uses current ERS vehicle states.
        """
        states = vehicle_states or self.get_vehicle_states()
        
        # Build requests from current vehicle objects (they have request_power)
        requests = {}
        for vid, v in self.vehicles.items():
            if vid in states:
                requests[vid] = v.request_power()
        
        allocation = self._allocate_power_ai(requests, states)
        self.allocation_history.append(allocation.copy())
        return allocation
    
    def step(self) -> Dict[str, Any]:
        """
        Execute one time step:
        1. ERS reads vehicle states
        2. ERS allocates power (AI)
        3. Vehicles update battery
        4. Return data for logging
        """
        # 1. Read states
        states_before = self.get_vehicle_states()
        
        # 2. Allocate power
        allocation = self.allocate_power(states_before)
        total_allocated = sum(allocation.values())
        self.grid_load_history.append(total_allocated)
        
        # 3. Update segment loads and vehicles receive power
        # Reset segment loads first
        for segment in self.road_segments.values():
            segment.current_load_kw = 0.0
        
        # Fixed battery percentage increase per step based on vehicle type
        BATTERY_INCREASE_PER_STEP = {
            VehicleType.TWO_WHEELER.value: 0.015,    # 0.015% per step
            VehicleType.THREE_WHEELER.value: 0.021,  # 0.021% per step
            VehicleType.FOUR_WHEELER.value: 0.025,   # 0.025% per step
        }
        
        # Process power allocation and update batteries
        for vid, power in allocation.items():
            if vid in self.vehicles:
                vehicle = self.vehicles[vid]
                # Update segment load
                if vehicle.current_segment_id and vehicle.current_segment_id in self.road_segments:
                    self.road_segments[vehicle.current_segment_id].add_load(power)
                # Apply fixed battery percentage increase based on vehicle type
                vtype = vehicle.vehicle_type.value
                battery_increase = BATTERY_INCREASE_PER_STEP.get(vtype, 0.025)
                if vehicle.battery_percent < 100 and power > 0:
                    vehicle.battery_percent = min(100, vehicle.battery_percent + battery_increase)
        
        # 4. Move ALL vehicles (even if they didn't receive power this step)
        for vid, vehicle in self.vehicles.items():
            # Ensure vehicle has a speed set
            if vehicle.speed_kmh <= 0:
                vehicle.speed_kmh = 60.0
            
            # Ensure vehicle has a segment assigned
            if (not vehicle.current_segment_id or vehicle.current_segment_id == "") and self.road_segments:
                # Assign to first segment (start of road)
                segments_list = sorted(self.road_segments.values(), key=lambda s: s.position_y)
                if segments_list:
                    first_seg = segments_list[0]
                    vehicle.current_segment_id = first_seg.segment_id
                    vehicle.position_x = first_seg.position_x
                    vehicle.position_y = 0.0  # Start at beginning of road
            
            # Simulate vehicle movement (simple forward movement)
            if vehicle.current_segment_id and vehicle.current_segment_id in self.road_segments:
                segment = self.road_segments[vehicle.current_segment_id]
                # Move vehicle forward: 1 step = 1 meter in Y direction
                distance_m = 1.0  # 1 meter per step
                vehicle.position_y += distance_m
                
                # If vehicle moves beyond segment, assign to next segment or wrap to start
                segment_end_y = segment.position_y + segment.segment_length_m
                if vehicle.position_y > segment_end_y:
                    # Find next segment or wrap to first (start of road)
                    segments_list = sorted(self.road_segments.values(), key=lambda s: s.position_y)
                    current_idx = next((i for i, s in enumerate(segments_list) if s.segment_id == segment.segment_id), 0)
                    next_idx = (current_idx + 1) % len(segments_list)
                    next_seg = segments_list[next_idx]
                    vehicle.current_segment_id = next_seg.segment_id
                    # Place vehicle at start of next segment, but keep the overflow distance
                    overflow = vehicle.position_y - segment_end_y
                    vehicle.position_y = next_seg.position_y + overflow
                
                # If vehicle reaches end of entire road (200m), wrap back to start
                total_road_length = sum(s.segment_length_m for s in self.road_segments.values())
                if vehicle.position_y >= total_road_length:
                    # Wrap back to start of road
                    segments_list = sorted(self.road_segments.values(), key=lambda s: s.position_y)
                    if segments_list:
                        vehicle.current_segment_id = segments_list[0].segment_id
                        vehicle.position_y = vehicle.position_y % total_road_length  # Wrap position
            elif self.road_segments:
                # Vehicle has no segment but segments exist - assign to first segment (start of road)
                segments_list = sorted(self.road_segments.values(), key=lambda s: s.position_y)
                if segments_list:
                    first_seg = segments_list[0]
                    vehicle.current_segment_id = first_seg.segment_id
                    vehicle.position_x = first_seg.position_x
                    vehicle.position_y = 0.0  # Start at beginning of road
        
        self.current_step += 1
        
        # 4. Build log data
        return {
            "step": self.current_step,
            "vehicle_states": self.get_vehicle_states(),
            "allocation": allocation,
            "grid_load_kw": total_allocated,
            "grid_utilization": total_allocated / self.config.max_grid_power_kw if self.config.max_grid_power_kw > 0 else 0,
            "road_segments": self.get_road_segments(),
        }
