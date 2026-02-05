"""
Streamlit Dashboard for ERS Digital Twin
Vehicle cards (2/3/4 wheelers), battery bars, power allocation graph, grid capacity meter.
"""

import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np

API_BASE = "http://localhost:8000"

st.set_page_config(page_title="ERS Digital Twin", page_icon="⚡", layout="wide")

# Custom styling with enhanced visuals and animations
st.markdown("""
<style>
    /* Main container styling */
    .main .block-container {
        padding-top: 1rem;
    }
    
    /* Vehicle card with glassmorphism effect */
    .vehicle-card {
        background: linear-gradient(135deg, rgba(30, 58, 95, 0.9) 0%, rgba(45, 90, 135, 0.9) 100%);
        border-radius: 16px;
        padding: 1.5rem;
        margin: 0.5rem 0;
        border-left: 5px solid #00d4aa;
        box-shadow: 0 8px 32px rgba(0, 212, 170, 0.15), 0 4px 16px rgba(0,0,0,0.3);
        backdrop-filter: blur(10px);
        transition: all 0.3s ease;
        position: relative;
        overflow: hidden;
    }
    .vehicle-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 40px rgba(0, 212, 170, 0.25), 0 6px 20px rgba(0,0,0,0.4);
        border-left-color: #00ffcc;
    }
    .vehicle-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: linear-gradient(45deg, transparent 40%, rgba(255,255,255,0.05) 50%, transparent 60%);
        animation: shimmer 3s infinite;
    }
    @keyframes shimmer {
        0% { transform: translateX(-100%); }
        100% { transform: translateX(100%); }
    }
    
    /* Metric box styling */
    .metric-box {
        background: linear-gradient(145deg, #1a1f2e 0%, #0e1117 100%);
        border: 1px solid rgba(0, 212, 170, 0.3);
        border-radius: 12px;
        padding: 1.2rem;
        text-align: center;
        transition: all 0.3s ease;
    }
    .metric-box:hover {
        border-color: #00d4aa;
        box-shadow: 0 0 20px rgba(0, 212, 170, 0.2);
    }
    
    /* Battery colors */
    .battery-low { color: #ff6b6b; text-shadow: 0 0 10px rgba(255, 107, 107, 0.5); }
    .battery-mid { color: #ffd93d; text-shadow: 0 0 10px rgba(255, 217, 61, 0.5); }
    .battery-high { color: #6bcb77; text-shadow: 0 0 10px rgba(107, 203, 119, 0.5); }
    
    /* Animated progress bar */
    .stProgress > div > div { 
        background: linear-gradient(90deg, #ff6b6b 0%, #ffd93d 50%, #6bcb77 100%);
        border-radius: 10px;
        animation: pulse 2s ease-in-out infinite;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.85; }
    }
    
    /* Section headers */
    .section-header {
        background: linear-gradient(90deg, #00d4aa 0%, #00a388 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 1.5rem;
        font-weight: 700;
        margin: 1rem 0;
    }
    
    /* Grid capacity meter */
    .grid-meter {
        background: linear-gradient(180deg, #1a2332 0%, #0d1117 100%);
        border-radius: 16px;
        padding: 1.5rem;
        border: 2px solid rgba(0, 212, 170, 0.4);
        box-shadow: 0 0 30px rgba(0, 212, 170, 0.1);
    }
    
    /* Info cards */
    .info-card {
        background: linear-gradient(135deg, #1e2d3d 0%, #152238 100%);
        border-radius: 12px;
        padding: 1rem;
        margin: 0.5rem 0;
        border: 1px solid rgba(255, 255, 255, 0.1);
        transition: all 0.3s ease;
    }
    .info-card:hover {
        border-color: rgba(0, 212, 170, 0.5);
        transform: scale(1.02);
    }
    
    /* Animated battery indicator */
    .battery-container {
        position: relative;
        width: 100%;
        height: 40px;
        background: #1a1f2e;
        border-radius: 20px;
        overflow: hidden;
        border: 2px solid #2d3748;
    }
    .battery-fill {
        height: 100%;
        border-radius: 18px;
        transition: width 0.5s ease, background 0.5s ease;
        position: relative;
        overflow: hidden;
    }
    .battery-fill::after {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent);
        animation: charge-flow 1.5s linear infinite;
    }
    @keyframes charge-flow {
        0% { transform: translateX(-100%); }
        100% { transform: translateX(100%); }
    }
    
    /* Glow effects */
    .glow-green { box-shadow: 0 0 20px rgba(107, 203, 119, 0.4); }
    .glow-yellow { box-shadow: 0 0 20px rgba(255, 217, 61, 0.4); }
    .glow-red { box-shadow: 0 0 20px rgba(255, 107, 107, 0.4); }
    
    /* Button styling */
    .stButton > button {
        background: linear-gradient(135deg, #00d4aa 0%, #00a388 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 1.5rem;
        font-weight: 600;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(0, 212, 170, 0.3);
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(0, 212, 170, 0.5);
    }
    
    /* Segment cards */
    .segment-card {
        background: linear-gradient(145deg, #1e3a5f 0%, #162d4a 100%);
        border-radius: 12px;
        padding: 1rem;
        border: 1px solid rgba(100, 150, 200, 0.3);
        transition: all 0.3s ease;
    }
    .segment-card:hover {
        border-color: rgba(100, 150, 200, 0.7);
        box-shadow: 0 0 15px rgba(100, 150, 200, 0.2);
    }
    
    /* Stats display */
    .stat-value {
        font-size: 2rem;
        font-weight: 700;
        background: linear-gradient(135deg, #00d4aa 0%, #00ffcc 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    
    /* Vehicle type badge */
    .vehicle-badge {
        display: inline-block;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.9rem;
        font-weight: 600;
        margin-right: 0.5rem;
    }
    .badge-2wheeler { background: linear-gradient(135deg, #ff9a56 0%, #ff6b6b 100%); }
    .badge-3wheeler { background: linear-gradient(135deg, #ffd93d 0%, #ffb347 100%); }
    .badge-4wheeler { background: linear-gradient(135deg, #6bcb77 0%, #4ecdc4 100%); }
    
    /* Charging rate display */
    .charging-rate {
        font-size: 0.85rem;
        padding: 0.3rem 0.6rem;
        background: rgba(0, 212, 170, 0.2);
        border-radius: 8px;
        border: 1px solid rgba(0, 212, 170, 0.4);
        display: inline-block;
        margin-top: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)


def api_get(path: str):
    try:
        r = requests.get(f"{API_BASE}{path}", timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        st.error("Backend unreachable. Start with: `cd backend && uvicorn main:app --reload`")
        return None
    except requests.exceptions.RequestException as e:
        st.error(f"Backend error: {e}")
        return None


def api_post(path: str, json=None):
    try:
        r = requests.post(f"{API_BASE}{path}", json=json, timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Backend error: {e}")
        return None


def battery_color(pct: float) -> str:
    if pct < 25:
        return "#ff6b6b"
    if pct < 60:
        return "#ffd93d"
    return "#6bcb77"


def vehicle_icon(vtype: str) -> str:
    icons = {"2_wheeler": "🛵", "3_wheeler": "🛺", "4_wheeler": "🚗"}
    return icons.get(vtype, "🚗")


def get_charging_rate(vtype: str) -> str:
    """Get the charging rate per step for each vehicle type."""
    rates = {
        "2_wheeler": "0.015%",
        "3_wheeler": "0.021%",
        "4_wheeler": "0.025%"
    }
    return rates.get(vtype, "0.025%")


def get_badge_class(vtype: str) -> str:
    """Get the CSS badge class for each vehicle type."""
    badges = {
        "2_wheeler": "badge-2wheeler",
        "3_wheeler": "badge-3wheeler",
        "4_wheeler": "badge-4wheeler"
    }
    return badges.get(vtype, "badge-4wheeler")


def get_glow_class(pct: float) -> str:
    """Get the glow class based on battery percentage."""
    if pct < 25:
        return "glow-red"
    elif pct < 60:
        return "glow-yellow"
    return "glow-green"


def create_3d_road_visualization(vehicles: dict, road_segments: dict, allocation: dict):
    """Create 3D visualization of vehicles on road segments."""
    fig = go.Figure()
    
    # Draw road segments as rectangular boxes
    segment_colors = {
        "Conductive_Rail": "rgba(100, 150, 200, 0.3)",
        "Inductive_Coil": "rgba(200, 150, 100, 0.3)",
        "Overhead_Line": "rgba(150, 200, 150, 0.3)",
    }
    
    for seg_id, seg in road_segments.items():
        seg_type = seg.get("segment_type", "Conductive_Rail")
        color = segment_colors.get(seg_type, "rgba(150, 150, 150, 0.3)")
        
        # Draw road segment as a box
        length = seg.get("segment_length_m", 100)
        width = seg.get("lanes", 2) * 3.5  # 3.5m per lane
        x = seg.get("position_x", 0)
        y = seg.get("position_y", 0)
        z = seg.get("position_z", 0)
        
        # Create box vertices
        x_box = [x - width/2, x + width/2, x + width/2, x - width/2, x - width/2]
        y_box = [y, y, y + length, y + length, y]
        z_box = [z, z, z, z, z]
        
        fig.add_trace(go.Scatter3d(
            x=x_box, y=y_box, z=z_box,
            mode='lines',
            line=dict(color=color, width=2),
            name=f"{seg.get('road_name', seg_id)} ({seg_type})",
            showlegend=True,
            hovertemplate=f"<b>{seg.get('road_name', seg_id)}</b><br>" +
                         f"Type: {seg_type}<br>" +
                         f"Capacity: {seg.get('grid_power_capacity_kw', 0)} kW<br>" +
                         f"Load: {seg.get('current_load_kw', 0)} kW<br>" +
                         f"Utilization: {seg.get('utilization', 0):.1f}%<extra></extra>"
        ))
    
    # Draw vehicles as 3D boxes with colors
    vehicle_colors_map = {}
    for vid, v in vehicles.items():
        vtype = v.get("vehicle_type", "4_wheeler")
        battery_pct = v.get("battery_percent", 50)
        color = battery_color(battery_pct)
        vehicle_colors_map[vid] = color
        
        # Vehicle position
        vx = v.get("position_x", 0)
        vy = v.get("position_y", 0)
        vz = v.get("position_z", 0) + 0.5  # Slightly above road
        length = v.get("length_m", 4.5)
        width = v.get("width_m", 1.8)
        height = v.get("height_m", 1.5)
        
        # Get allocated power
        allocated = allocation.get(vid, 0)
        
        # Create vehicle box (simplified representation)
        # Bottom rectangle
        x_veh = [vx - width/2, vx + width/2, vx + width/2, vx - width/2, vx - width/2]
        y_veh = [vy, vy, vy + length, vy + length, vy]
        z_veh = [vz, vz, vz, vz, vz]
        
        # Top rectangle
        x_veh += [vx - width/2, vx + width/2, vx + width/2, vx - width/2, vx - width/2]
        y_veh += [vy, vy, vy + length, vy + length, vy]
        z_veh += [vz + height, vz + height, vz + height, vz + height, vz + height]
        
        fig.add_trace(go.Scatter3d(
            x=x_veh, y=y_veh, z=z_veh,
            mode='lines+markers',
            marker=dict(size=5, color=color),
            line=dict(color=color, width=3),
            name=f"{vid} ({vtype})",
            showlegend=True,
            hovertemplate=f"<b>{vid}</b> - {v.get('model_name', 'Vehicle')}<br>" +
                         f"Type: {vtype}<br>" +
                         f"Battery: {battery_pct:.1f}%<br>" +
                         f"Allocated Power: {allocated:.2f} kW<br>" +
                         f"Position: ({vx:.1f}, {vy:.1f})<br>" +
                         f"Segment: {v.get('current_segment_id', 'N/A')}<extra></extra>"
        ))
    
    # Update layout
    fig.update_layout(
        title="3D Road System Visualization",
        scene=dict(
            xaxis_title="X (m)",
            yaxis_title="Y (m) - Road Direction",
            zaxis_title="Z (m)",
            aspectmode="data",
            camera=dict(
                eye=dict(x=1.5, y=1.5, z=1.2)
            )
        ),
        height=600,
        margin=dict(l=0, r=0, t=30, b=0),
    )
    
    return fig


# Sidebar: Vehicle selection and battery input
st.sidebar.markdown("""
<div style="text-align: center; padding: 1rem 0;">
    <span style="font-size: 2rem;">⚡</span>
    <h2 style="background: linear-gradient(135deg, #00d4aa 0%, #00ffcc 100%);
               -webkit-background-clip: text; -webkit-text-fill-color: transparent;
               margin: 0.5rem 0; font-weight: 800;">ERS Digital Twin</h2>
</div>
""", unsafe_allow_html=True)
st.sidebar.markdown("---")
st.sidebar.markdown("### 🚗 Configure Vehicle")

vehicle_type_options = {
    "🛵 2 Wheeler (0.015%/step)": "2_wheeler",
    "🛺 3 Wheeler (0.021%/step)": "3_wheeler",
    "🚗 4 Wheeler (0.025%/step)": "4_wheeler",
}
selected_label = st.sidebar.selectbox(
    "Vehicle type",
    options=list(vehicle_type_options.keys()),
    index=2,
    help="Choose 2-wheeler, 3-wheeler, or 4-wheeler for the simulation. Each has a different charging rate per step.",
)
vehicle_type = vehicle_type_options[selected_label]

st.sidebar.markdown("### 🔋 Initial Battery")
battery_percent = st.sidebar.slider(
    "Initial battery level (%)",
    min_value=0,
    max_value=100,
    value=45,
    step=5,
    help="Set the starting battery percentage. Lower levels receive more energy from the ERS grid.",
)

# Visual battery indicator in sidebar
battery_col = "#ff6b6b" if battery_percent < 25 else "#ffd93d" if battery_percent < 60 else "#6bcb77"
st.sidebar.markdown(f"""
<div style="background: #1a1f2e; border-radius: 10px; height: 20px; margin: 0.5rem 0; overflow: hidden; border: 1px solid #2d3748;">
    <div style="width: {battery_percent}%; height: 100%; background: {battery_col}; border-radius: 8px;"></div>
</div>
<div style="text-align: center; color: {battery_col}; font-weight: bold;">{battery_percent}%</div>
""", unsafe_allow_html=True)

st.sidebar.markdown("---")
if st.sidebar.button("▶ Start Simulation", use_container_width=True, type="primary"):
    # Reset position tracking when starting new simulation
    if "prev_position_y" in st.session_state:
        del st.session_state.prev_position_y
    if "prev_position_x" in st.session_state:
        del st.session_state.prev_position_x
    api_post("/simulation/start", json={"vehicle_type": vehicle_type, "battery_percent": battery_percent})
    st.rerun()

state = api_get("/simulation/state")

if state is None:
    st.warning("Start the backend first: `cd backend && uvicorn main:app --reload`")
    st.stop()

vehicles = state.get("vehicle_states", {})
if not vehicles:
    st.info("No simulation running. Choose a **vehicle type** and **battery level** above, then click **Start Simulation**.")
    st.stop()

# Single-vehicle mode: take the first (and only) vehicle
vehicle_id = next(iter(vehicles))
vehicle = vehicles[vehicle_id]

# Main layout with enhanced header
st.markdown("""
<div style="background: linear-gradient(135deg, #0d1117 0%, #1a2332 50%, #0d1117 100%); 
            padding: 2rem; border-radius: 20px; margin-bottom: 1.5rem;
            border: 1px solid rgba(0, 212, 170, 0.3); box-shadow: 0 0 40px rgba(0, 212, 170, 0.1);">
    <div style="display: flex; justify-content: space-between; align-items: center;">
        <div>
            <h1 style="background: linear-gradient(135deg, #00d4aa 0%, #00ffcc 50%, #00d4aa 100%);
                       -webkit-background-clip: text; -webkit-text-fill-color: transparent;
                       font-size: 2.5rem; font-weight: 800; margin: 0;">
                ⚡ Electric Road System
            </h1>
            <p style="color: #888; margin-top: 0.5rem; font-size: 1.1rem;">Digital Twin Simulation Dashboard</p>
        </div>
        <div style="text-align: right;">
""", unsafe_allow_html=True)

st.markdown(f"""
            <div style="background: rgba(0, 212, 170, 0.15); padding: 0.8rem 1.5rem; border-radius: 12px; 
                        border: 1px solid rgba(0, 212, 170, 0.4);">
                <div style="color: #888; font-size: 0.8rem;">Simulation Step</div>
                <div style="font-size: 2rem; font-weight: bold; color: #00d4aa;">{state['step']}</div>
            </div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# Grid capacity meter
col_g1, col_g2, col_g3 = st.columns([1, 2, 1])
with col_g2:
    util = state.get("grid_utilization", 0) or 0
    load = state.get("grid_load_kw", 0) or 0
    max_p = state.get("max_grid_power_kw", 500) or 500
    
    # Determine color based on utilization
    if util < 0.5:
        util_color = "#6bcb77"
        util_status = "Optimal"
    elif util < 0.8:
        util_color = "#ffd93d"
        util_status = "Moderate"
    else:
        util_color = "#ff6b6b"
        util_status = "High Load"
    
    st.markdown(f"""
    <div class="grid-meter">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem;">
            <span style="font-size: 1.3rem; font-weight: 700; color: #00d4aa;">⚡ Grid Capacity Meter</span>
            <span style="background: {util_color}; color: #000; padding: 0.3rem 0.8rem; border-radius: 20px; font-weight: 600; font-size: 0.85rem;">
                {util_status}
            </span>
        </div>
        <div style="background: #1a1f2e; border-radius: 12px; height: 30px; overflow: hidden; border: 1px solid #2d3748;">
            <div style="width: {min(100, util*100)}%; height: 100%; background: linear-gradient(90deg, #00d4aa, {util_color}); 
                        border-radius: 10px; transition: width 0.5s ease; position: relative; overflow: hidden;">
                <div style="position: absolute; inset: 0; background: linear-gradient(90deg, transparent, rgba(255,255,255,0.2), transparent); 
                            animation: charge-flow 1.5s linear infinite;"></div>
            </div>
        </div>
        <div style="display: flex; justify-content: space-between; margin-top: 1rem;">
            <div>
                <span style="color: #888; font-size: 0.85rem;">Current Load</span>
                <div style="font-size: 1.5rem; font-weight: bold; color: {util_color};">{load:.1f} kW</div>
            </div>
            <div style="text-align: center;">
                <span style="color: #888; font-size: 0.85rem;">Utilization</span>
                <div style="font-size: 1.5rem; font-weight: bold; color: {util_color};">{util*100:.1f}%</div>
            </div>
            <div style="text-align: right;">
                <span style="color: #888; font-size: 0.85rem;">Max Capacity</span>
                <div style="font-size: 1.5rem; font-weight: bold; color: #00d4aa;">{max_p} kW</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Single vehicle display
st.markdown('<p class="section-header">⚡ Active Vehicle</p>', unsafe_allow_html=True)
vtype = vehicle.get("vehicle_type", "4_wheeler")
pct = vehicle.get("battery_percent", 0)
cap = vehicle.get("battery_capacity", 50)
max_ch = vehicle.get("max_charging_power", 50)
model = vehicle.get("model_name", "N/A")
color_name = vehicle.get("color", "")
segment_id = vehicle.get("current_segment_id", "N/A")
allocated = state.get("allocation", {}).get(vehicle_id, 0)
pos_x = vehicle.get("position_x", 0)
pos_y = vehicle.get("position_y", 0)
col_hex = battery_color(pct)
charging_rate = get_charging_rate(vtype)
badge_class = get_badge_class(vtype)
glow_class = get_glow_class(pct)

# Calculate battery fill gradient based on percentage
if pct < 25:
    fill_gradient = "linear-gradient(90deg, #ff6b6b 0%, #ff8888 100%)"
elif pct < 60:
    fill_gradient = "linear-gradient(90deg, #ff6b6b 0%, #ffd93d 100%)"
else:
    fill_gradient = "linear-gradient(90deg, #ffd93d 0%, #6bcb77 100%)"

# Single vehicle card + large battery bar
col_v1, col_v2 = st.columns([1, 1])
with col_v1:
    st.markdown(f"""
    <div class="vehicle-card">
        <div style="display: flex; align-items: center; margin-bottom: 0.8rem;">
            <span style="font-size: 2.5rem; margin-right: 0.8rem;">{vehicle_icon(vtype)}</span>
            <div>
                <span class="vehicle-badge {badge_class}">{vtype.replace('_', ' ').title()}</span>
                <div style="font-size: 1.2rem; font-weight: 600; margin-top: 0.3rem;">{model}</div>
            </div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.8rem; margin-top: 1rem;">
            <div class="info-card">
                <div style="color: #888; font-size: 0.8rem;">🔋 Battery</div>
                <div style="color:{col_hex}; font-size: 1.5rem; font-weight: bold;">{pct:.2f}%</div>
            </div>
            <div class="info-card">
                <div style="color: #888; font-size: 0.8rem;">⚡ Allocated</div>
                <div style="color: #00d4aa; font-size: 1.5rem; font-weight: bold;">{allocated:.2f} kW</div>
            </div>
            <div class="info-card">
                <div style="color: #888; font-size: 0.8rem;">📍 Segment</div>
                <div style="color: #fff; font-size: 1rem; font-weight: 600;">{segment_id or '—'}</div>
            </div>
            <div class="info-card">
                <div style="color: #888; font-size: 0.8rem;">📊 Capacity</div>
                <div style="color: #fff; font-size: 1rem; font-weight: 600;">{cap} kWh</div>
            </div>
        </div>
        <div class="charging-rate" style="margin-top: 1rem;">
            ⚡ Charging Rate: <strong>{charging_rate}</strong> per step
        </div>
    </div>
    """, unsafe_allow_html=True)
with col_v2:
    st.markdown("""
    <div style="background: linear-gradient(145deg, #1a1f2e 0%, #0e1117 100%); 
                border-radius: 16px; padding: 1.5rem; border: 1px solid rgba(0, 212, 170, 0.3);">
        <div style="color: #00d4aa; font-weight: 600; margin-bottom: 1rem; font-size: 1.1rem;">
            🔋 Battery Status
        </div>
    """, unsafe_allow_html=True)
    
    # Custom animated battery bar
    st.markdown(f"""
        <div class="battery-container {glow_class}">
            <div class="battery-fill" style="width: {pct}%; background: {fill_gradient};">
            </div>
        </div>
        <div style="display: flex; justify-content: space-between; margin-top: 0.8rem;">
            <span style="color: #888;">0%</span>
            <span style="color:{col_hex}; font-size: 1.8rem; font-weight: bold;">{pct:.2f}%</span>
            <span style="color: #888;">100%</span>
        </div>
    """, unsafe_allow_html=True)
    
    # Charging rate info
    st.markdown(f"""
        <div style="margin-top: 1.5rem; padding: 1rem; background: rgba(0, 212, 170, 0.1); 
                    border-radius: 10px; border: 1px solid rgba(0, 212, 170, 0.3);">
            <div style="color: #888; font-size: 0.85rem; margin-bottom: 0.5rem;">
                ⚡ Charging Rate per Step
            </div>
            <div style="display: flex; justify-content: space-between; font-size: 0.9rem;">
                <span>🛵 2-Wheeler: <strong style="color: #ff9a56;">0.015%</strong></span>
                <span>🛺 3-Wheeler: <strong style="color: #ffd93d;">0.021%</strong></span>
                <span>🚗 4-Wheeler: <strong style="color: #6bcb77;">0.025%</strong></span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Position and movement
st.markdown('<p class="section-header">📍 Vehicle Position on ERS</p>', unsafe_allow_html=True)
road_segments = state.get("road_segments", {})
speed_kmh = vehicle.get("speed_kmh", 60.0)

# Store previous position in session state for delta calculation
if "prev_position_y" not in st.session_state:
    st.session_state.prev_position_y = pos_y
if "prev_position_x" not in st.session_state:
    st.session_state.prev_position_x = pos_x

delta_y = pos_y - st.session_state.prev_position_y
delta_x = pos_x - st.session_state.prev_position_x

pos_col1, pos_col2, pos_col3, pos_col4 = st.columns(4)
with pos_col1:
    st.metric("Position X (m)", f"{pos_x:.1f}", delta=f"{delta_x:+.1f}", help="Lateral position on the road")
with pos_col2:
    st.metric("Position Y (m)", f"{pos_y:.1f}", delta=f"{delta_y:+.1f}", help="Position along road direction — increases as you advance steps")
with pos_col3:
    st.metric("Current segment", segment_id or "—", help="Road segment where the vehicle is charging")
with pos_col4:
    st.metric("Speed", f"{speed_kmh:.1f} km/h", help="Vehicle speed")

# Update session state for next render
st.session_state.prev_position_y = pos_y
st.session_state.prev_position_x = pos_x

st.caption("💡 **Advance steps** to see the vehicle move along the road (Position Y increases) and battery level change.")

# 3D Road Visualization
st.markdown('<p class="section-header">🛣️ 3D Road System Visualization</p>', unsafe_allow_html=True)
if road_segments:
    fig_3d = create_3d_road_visualization(vehicles, road_segments, state.get("allocation", {}))
    # Enhance 3D plot styling
    fig_3d.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        scene=dict(
            bgcolor='rgba(13, 17, 23, 0.95)',
            xaxis=dict(backgroundcolor='rgba(13, 17, 23, 0.95)', gridcolor='rgba(0, 212, 170, 0.2)', 
                      showbackground=True, color='#888'),
            yaxis=dict(backgroundcolor='rgba(13, 17, 23, 0.95)', gridcolor='rgba(0, 212, 170, 0.2)', 
                      showbackground=True, color='#888'),
            zaxis=dict(backgroundcolor='rgba(13, 17, 23, 0.95)', gridcolor='rgba(0, 212, 170, 0.2)', 
                      showbackground=True, color='#888'),
        ),
        font=dict(color='#888'),
        title=dict(font=dict(color='#00d4aa', size=18)),
    )
    st.plotly_chart(fig_3d, use_container_width=True)
else:
    st.markdown("""
    <div style="background: rgba(0, 212, 170, 0.1); padding: 1.5rem; border-radius: 12px; 
                border: 1px solid rgba(0, 212, 170, 0.3); text-align: center;">
        <span style="font-size: 2rem;">🛣️</span>
        <p style="color: #888; margin-top: 0.5rem;">Run a simulation step to see 3D visualization and road segments.</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Road Segments Info
if road_segments:
    st.markdown('<p class="section-header">🔌 Road Segments & Grid Power</p>', unsafe_allow_html=True)
    seg_cols = st.columns(min(len(road_segments), 5))
    for i, (seg_id, seg) in enumerate(road_segments.items()):
        with seg_cols[i % len(seg_cols)]:
            util = seg.get("utilization", 0)
            cap = seg.get("grid_power_capacity_kw", 0)
            load = seg.get("current_load_kw", 0)
            seg_type = seg.get("segment_type", "Unknown")
            seg_name = seg.get('road_name', seg_id)
            
            # Color based on utilization
            if util < 50:
                seg_color = "#6bcb77"
            elif util < 80:
                seg_color = "#ffd93d"
            else:
                seg_color = "#ff6b6b"
            
            st.markdown(f"""
            <div class="segment-card">
                <div style="font-weight: 600; color: #fff; margin-bottom: 0.5rem;">{seg_name}</div>
                <div style="font-size: 1.3rem; font-weight: bold; color: {seg_color};">{load:.1f}/{cap:.0f} kW</div>
                <div style="margin: 0.5rem 0;">
                    <div style="background: #1a1f2e; border-radius: 6px; height: 8px; overflow: hidden;">
                        <div style="width: {min(100, util)}%; height: 100%; background: {seg_color}; border-radius: 6px;"></div>
                    </div>
                </div>
                <div style="color: {seg_color}; font-size: 0.85rem;">{util:.1f}% utilization</div>
                <div style="color: #666; font-size: 0.75rem; margin-top: 0.3rem;">{seg_type} | {seg.get('lanes', 2)} lanes</div>
            </div>
            """, unsafe_allow_html=True)

st.markdown("---")

# Power allocation & step control
st.markdown('<p class="section-header">🎮 Simulation Controls</p>', unsafe_allow_html=True)

col_a, col_b, col_c = st.columns([1, 1, 2])

with col_a:
    st.markdown("""
    <div style="background: linear-gradient(145deg, #1a1f2e 0%, #0e1117 100%); 
                padding: 1rem; border-radius: 12px; border: 1px solid rgba(0, 212, 170, 0.3);">
        <div style="color: #888; font-size: 0.85rem; margin-bottom: 0.5rem;">Quick Step</div>
    </div>
    """, unsafe_allow_html=True)
    if st.button("⏭ Advance 1 Step", use_container_width=True, type="primary"):
        api_post("/simulation/step")
        st.rerun()

with col_b:
    st.markdown("""
    <div style="background: linear-gradient(145deg, #1a1f2e 0%, #0e1117 100%); 
                padding: 1rem; border-radius: 12px; border: 1px solid rgba(0, 212, 170, 0.3);">
        <div style="color: #888; font-size: 0.85rem; margin-bottom: 0.5rem;">Multiple Steps</div>
    </div>
    """, unsafe_allow_html=True)
    n = st.number_input("Steps", min_value=1, max_value=50, value=5, label_visibility="collapsed")
    if st.button(f"⏭ Advance {n} Steps", use_container_width=True, type="primary"):
        api_post(f"/simulation/steps/{n}")
        st.rerun()

with col_c:
    allocation = state.get("allocation", {})
    alloc_kw = allocation.get(vehicle_id, 0.0)
    
    st.markdown(f"""
    <div style="background: linear-gradient(145deg, #1a1f2e 0%, #0e1117 100%); 
                padding: 1.5rem; border-radius: 12px; border: 1px solid rgba(0, 212, 170, 0.3);">
        <div style="color: #00d4aa; font-weight: 600; margin-bottom: 1rem;">⚡ Power Allocation (Current Step)</div>
        <div style="display: flex; align-items: center; justify-content: center; margin-bottom: 1rem;">
            <span style="font-size: 2.5rem; font-weight: bold; color: #00d4aa;">{alloc_kw:.2f}</span>
            <span style="color: #888; font-size: 1.2rem; margin-left: 0.5rem;">kW</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    if allocation:
        df = pd.DataFrame([{"Vehicle": k, "Power (kW)": v} for k, v in allocation.items()])
        fig = px.bar(df, x="Vehicle", y="Power (kW)", color="Power (kW)",
                     color_continuous_scale=[[0, '#00a388'], [0.5, '#00d4aa'], [1, '#00ffcc']], 
                     title="")
        fig.update_layout(
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            font=dict(color='#888'),
            xaxis=dict(gridcolor='rgba(0, 212, 170, 0.1)'),
            yaxis=dict(gridcolor='rgba(0, 212, 170, 0.1)'),
        )
        fig.update_traces(marker_line_color='rgba(0, 212, 170, 0.5)', marker_line_width=1.5)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.markdown("""
        <div style="text-align: center; color: #888; padding: 1rem;">
            Advance a step to see power allocation.
        </div>
        """, unsafe_allow_html=True)

st.markdown("---")

# Replay / Analysis
st.markdown('<p class="section-header">📊 Replay & Analysis</p>', unsafe_allow_html=True)
runs = api_get("/runs")
run_id = state.get("run_id")
if runs and runs.get("runs"):
    run_options = {f"Run {r['run_id']} ({r['started_at'][:19]}) - {r.get('total_steps', 0)} steps": r["run_id"] for r in runs["runs"]}
    selected = st.selectbox("Select run for replay", list(run_options.keys()), index=0)
    if selected:
        replay_run_id = run_options[selected]
        steps_data = api_get(f"/runs/{replay_run_id}/steps")
        if steps_data and steps_data.get("steps"):
            steps = steps_data["steps"]
            df_steps = pd.DataFrame([
                {
                    "Step": s["step"],
                    "Grid Load (kW)": s["grid_load_kw"],
                    "Utilization %": s["grid_utilization"] * 100,
                }
                for s in steps
            ])
            if not df_steps.empty:
                # Grid load over time with enhanced styling
                fig2 = px.line(df_steps, x="Step", y="Grid Load (kW)", title="Grid Load Over Time")
                fig2.update_layout(
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#888'),
                    title=dict(font=dict(color='#00d4aa')),
                    xaxis=dict(gridcolor='rgba(0, 212, 170, 0.1)', color='#888'),
                    yaxis=dict(gridcolor='rgba(0, 212, 170, 0.1)', color='#888'),
                )
                fig2.update_traces(line=dict(color='#00d4aa', width=3))
                st.plotly_chart(fig2, use_container_width=True)
                
                # Battery levels over time for all vehicles
                battery_data = []
                for step in steps:
                    step_num = step["step"]
                    for vid, vstate in step.get("vehicle_states", {}).items():
                        battery_data.append({
                            "Step": step_num,
                            "Vehicle": vid,
                            "Battery %": vstate.get("battery_percent", 0),
                            "Vehicle Type": vstate.get("vehicle_type", "unknown")
                        })
                
                if battery_data:
                    df_battery = pd.DataFrame(battery_data)
                    fig3 = px.line(df_battery, x="Step", y="Battery %", color="Vehicle", 
                                   title="Battery Levels Over Time",
                                   hover_data=["Vehicle Type"],
                                   color_discrete_sequence=['#00d4aa', '#ff9a56', '#ffd93d', '#6bcb77', '#4ecdc4'])
                    fig3.update_layout(
                        paper_bgcolor='rgba(0,0,0,0)',
                        plot_bgcolor='rgba(0,0,0,0)',
                        font=dict(color='#888'),
                        title=dict(font=dict(color='#00d4aa')),
                        xaxis=dict(gridcolor='rgba(0, 212, 170, 0.1)', color='#888'),
                        yaxis=dict(gridcolor='rgba(0, 212, 170, 0.1)', color='#888'),
                        legend=dict(bgcolor='rgba(0,0,0,0.3)', bordercolor='rgba(0, 212, 170, 0.3)'),
                    )
                    fig3.update_traces(line=dict(width=3))
                    st.plotly_chart(fig3, use_container_width=True)
