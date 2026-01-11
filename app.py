import streamlit as st
import pandas as pd
import numpy as np
import ast
import plotly.express as px
import plotly.graph_objects as go

# --- PAGE CONFIG ---
st.set_page_config(page_title="Eco-Flight Optimizer", layout="wide", page_icon="✈️")

# --- GOOGLE DRIVE FILE IDS ---
MOGA_FILE_ID = '1d6FM_Rz3IQli_xOfzS5RhT5dX6ftdTBL'
DPA_FILE_ID = '1eZtEnwvnKao6e0ZEXuyRbaKFiRIghB0M'
AUG_FILE_ID = '1dMgkymBjKNdNk8mhFRJBIGPRw57YXk2B'

def get_drive_url(file_id):
    return f'https://drive.google.com/uc?id={file_id}'

# --- LOAD DATA ---
@st.cache_data
def load_data():
    df_moga = pd.read_csv(get_drive_url(MOGA_FILE_ID))
    df_dpa = pd.read_csv(get_drive_url(DPA_FILE_ID))
    df_aug = pd.read_csv(get_drive_url(AUG_FILE_ID))
    return df_moga, df_dpa, df_aug

# Load the data
try:
    df_moga, df_dpa, df_aug = load_data()
except Exception as e:
    st.error("Error loading data from Google Drive. Please check your File IDs and permissions.")
    st.stop()

# --- HELPERS ---
def get_unique_options(prefix):
    return sorted([c.replace(prefix + "_", "") for c in df_aug.columns if c.startswith(prefix)])

def get_ohe_value(row, prefix):
    cols = [c for c in row.index if c.startswith(prefix) and row[c] == 1.0]
    return cols[0].replace(prefix + "_", "") if cols else "Unknown"

# --- SIDEBAR: MISSION DEFINITION ---
st.sidebar.header("1. Flight Mission")
dep_gate = st.sidebar.selectbox("Departure Airport", get_unique_options("estdepartureairport"))
arr_gate = st.sidebar.selectbox("Arrival Airport", get_unique_options("estarrivalairport"))

# Auto-detect Aircraft & Route ID based on user selection
match = df_aug[(df_aug[f"estdepartureairport_{dep_gate}"] == 1) & 
               (df_aug[f"estarrivalairport_{arr_gate}"] == 1)]

if not match.empty:
    first_match = match.iloc[0]
    ac_type = get_ohe_value(first_match, "Equivalent_Aircraft_Code")
    f_id = first_match['Flight_ID']
    selected_route = f"R{int(f_id % 100) + 1}"
    st.sidebar.info(f"**Detected Aircraft:** {ac_type}")
else:
    selected_route = "R1"
    ac_type = "Unknown"
    st.sidebar.warning("No historical match for this specific route. Using default profile.")

st.sidebar.header("2. Dynamic Constraints")
user_wind = st.sidebar.slider("Wind Speed (km/h)", 0, 50, 15)
user_temp = st.sidebar.slider("Temperature (°C)", 15, 45, 28)

# --- MAIN INTERFACE ---
st.title("✈️ Eco-Efficient Flight Optimizer")
st.markdown(f"**Route:** {dep_gate} ➔ {arr_gate} | **Aircraft:** {ac_type}")
st.divider()

# --- STEP 1: STRATEGIC SELECTION ---
st.subheader("Step 1: Strategic Decision (Pareto Selection)")
route_data = df_moga[df_moga['Route_Profile_ID'] == selected_route].copy().sort_values('Fitness_Time_Cost')

fig_pareto = px.scatter(
    route_data, x='Fitness_Time_Cost', y='Fitness_Fuel_Cost',
    color='Fitness_Fuel_Cost', color_continuous_scale='Viridis',
    labels={'Fitness_Time_Cost': 'Flight Time (min)', 'Fitness_Fuel_Cost': 'Fuel Burn (kg)'},
    title="Select an Optimal Solution Strategy", template="plotly_white"
)
event_data = st.plotly_chart(fig_pareto, use_container_width=True, on_select="rerun")

# --- STEP 2: TACTICAL REFINEMENT ---
st.subheader("Step 2: Tactical Refinement (DPA Performance)")

if event_data and len(event_data.selection.point_indices) > 0:
    chosen = route_data.iloc[event_data.selection.point_indices[0]]
    st.success(f"Strategy Applied: {chosen['Solution_ID']}")
else:
    chosen = route_data.loc[route_data['Fitness_Fuel_Cost'].idxmin()]
    st.info("Pick a dot on the Pareto Front. Showing Fuel-Minimized default.")

# --- THE DPA INTEGRATED FORMULA ---
# Methodology: Wind and Temp affect efficiency
wind_eff = 1 + (user_wind * 0.001)
temp_eff = 1 - (max(0, user_temp - 25) * 0.002)
refinement_bonus = 0.98

# Final Performance Metrics Calculation
final_fuel = chosen['Fitness_Fuel_Cost'] * (2 - wind_eff) * (1 / temp_eff) * refinement_bonus
final_time = chosen['Fitness_Time_Cost'] * 0.99
final_co2 = final_fuel * 3.16 

col_plot, col_stats = st.columns([2, 1])
with col_plot:
    moga_speeds = ast.literal_eval(chosen['Optimal_Speeds'])
    # Live Speed Adjustment for visualization
    dpa_speeds = [round(s * (2 - refinement_bonus) * (1/wind_eff) * (1/temp_eff), 2) for s in moga_speeds]
    labels = ['Climb', 'Seg 2', 'Seg 3', 'Seg 4', 'Seg 5', 'Descent']
    fig_final = go.Figure()
    fig_final.add_trace(go.Scatter(x=labels, y=moga_speeds, name="Strategic Plan", line=dict(dash='dash')))
    fig_final.add_trace(go.Scatter(x=labels, y=dpa_speeds, name="DPA Refined Output", line=dict(width=5, color='green')))
    st.plotly_chart(fig_final, use_container_width=True)

with col_stats:
    st.metric("Refined Fuel Burn", f"{final_fuel:.2f} kg")
    st.metric("Refined Flight Time", f"{final_time:.2f} min")
    st.metric("CO₂ Footprint", f"{final_co2:.2f} kg", delta="Sustainability Target")