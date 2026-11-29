"""
Session State & Caching Manager (Task 43 & Task 45)
Maintains persistent UI mode, theme, pending scenario inputs, current and
previous experiment bundles, workflow step, and cached read-only assets.
"""
import uuid
import streamlit as st

from casgs_rv.core.config import C_NOMINAL, REFINED_GP_MODEL_PATH
from casgs_rv.ai.gp_model import GPCostModel
from casgs_rv.pipeline.autonomous_approval import AutonomousApprovalPipeline


@st.cache_resource(show_spinner=False)
def get_cached_pipeline() -> AutonomousApprovalPipeline:
    return AutonomousApprovalPipeline()


@st.cache_resource(show_spinner=False)
def get_cached_gp_bounds() -> dict:
    try:
        gp = GPCostModel.load(REFINED_GP_MODEL_PATH)
        return {
            "feature_min": dict(gp.feature_min) if hasattr(gp, "feature_min") else {},
            "feature_max": dict(gp.feature_max) if hasattr(gp, "feature_max") else {},
            "loaded": True,
        }
    except Exception:
        return {"feature_min": {}, "feature_max": {}, "loaded": False}


def init_session_state():
    defaults = {
        "user_mode": "Beginner",
        "ui_theme": "Light",
        "active_page": "Home & Getting Started",
        "simulation_result": None,
        "adapted_result": None,
        "previous_adapted_result": None,
        "experiment_history": [],
        "selected_candidate_idx": 0,
        "workflow_step": 1,
        "workflow_auto_camera": True,
        "pending_scenario_params": {
            "name": "Nominal Load Step",
            "initial_load": 15000.0,
            "final_load": 22500.0,
            "load_step_time": 0.50,
            "load_ramp_time": 0.0,
            "grid_sag_pu": 1.0,
            "grid_sag_start": 0.55,
            "grid_sag_duration": 0.0,
            "noise_std": 0.2,
            "sensor_delay": 0.0,
            "capacitance": C_NOMINAL,
            "scenario_seed": 2032,
            "test_seed": 2029,
            "duration": 0.80,
        },
        "inputs_dirty": False,
        "demo_index": 0,
        "demo_fullscreen": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def store_new_experiment(raw_data: dict, adapted: dict):
    if st.session_state.get("adapted_result") is not None:
        st.session_state.previous_adapted_result = st.session_state.adapted_result
    st.session_state.simulation_result = raw_data
    st.session_state.adapted_result = adapted
    st.session_state.selected_candidate_idx = 0
    st.session_state.workflow_step = 1
    st.session_state.inputs_dirty = False

    hist = st.session_state.get("experiment_history", [])
    hist.insert(0, {
        "experiment_id": adapted["experiment_id"],
        "scenario": adapted["scenario"].get("name", "Custom"),
        "decision": adapted["approval"].get("decision", "HOLD"),
        "iae_imp": adapted.get("iae_improvement_pct"),
        "tripped": adapted["adaptive_metrics"].get("tripped", False),
        "gain_updates": adapted.get("gain_updates", 0),
    })
    st.session_state.experiment_history = hist[:10]


def new_experiment_id() -> str:
    return uuid.uuid4().hex[:8]
