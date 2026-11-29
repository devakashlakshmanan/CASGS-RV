"""Page 5: Safety & Fault Laboratory (Tasks 32–34)."""
from dataclasses import replace
import pandas as pd
import streamlit as st

from casgs_rv.core.config import C_NOMINAL, REFINED_SAFE_GAIN_PATH, STARTUP_KI, STARTUP_KP
from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.protected_simulation import simulate_protected
from casgs_rv.evaluation.metrics import evaluate
from casgs_rv.dashboard.components import (
    event_timeline,
    page_header,
    render_telemetry_grid,
    section_heading,
)
from casgs_rv.dashboard.charts import render_chart, voltage_current_chart
from casgs_rv.dashboard.services.playback_adapter import build_playback_frames
from casgs_rv.dashboard.services.simulation_adapter import serialize_simulation_result
from casgs_rv.dashboard.services.state_manager import get_cached_pipeline, new_experiment_id
from casgs_rv.dashboard.utils import run_dashboard_simulation
from casgs_rv.dashboard.scene3d.scene_component import render_3d_laboratory
from experiments.final_benchmark import get_final_scenarios


FAULT_SCENARIOS = {
    "AI Failure Injection (ai_failure)": {
        "kind": "fault",
        "fault_type": "ai_failure",
        "highlight": "ai_supervisor",
        "desc": "Injects an AI supervisory failure at t = 0.40 s. Runtime monitor locks AI and preserves deterministic startup PI control.",
    },
    "Sensor Failure Injection (sensor_failure)": {
        "kind": "fault",
        "fault_type": "sensor_failure",
        "highlight": "voltage_sensor",
        "desc": "Injects a voltage sensor failure at t = 0.40 s. Runtime protection detects unhealthy telemetry and applies configured protection.",
    },
    "NaN Sensor Measurement (sensor_nan)": {
        "kind": "fault",
        "fault_type": "sensor_nan",
        "highlight": "voltage_sensor",
        "desc": "Injects NaN voltage readings at t = 0.40 s. Runtime monitor triggers immediate protective trip and locks AI.",
    },
    "Sensor Bias Injection (sensor_bias)": {
        "kind": "fault",
        "fault_type": "sensor_bias",
        "highlight": "voltage_sensor",
        "desc": "Injects a persistent voltage measurement offset at t = 0.40 s to test runtime anomaly handling.",
    },
    "High Sensor Noise (Gate 2 HOLD)": {
        "kind": "scenario",
        "scenario_name": "Sensor Noise",
        "highlight": "voltage_sensor",
        "desc": "Elevated measurement noise degrades Gate 2 sensor certainty below 70%, withholding AI deployment safely.",
    },
    "Combined Disturbances (Hard Trip Limitation)": {
        "kind": "scenario",
        "scenario_name": "Combined Disturbances",
        "highlight": "dc_capacitor",
        "desc": "Simultaneous 3→30 kW load step, 15% grid sag, and 1.4 mF capacitance triggers hard 720–880 V protective trip.",
    },
}


def render_safety_lab_page():
    theme = st.session_state.get("ui_theme", "Light")
    mode = st.session_state.get("user_mode", "Beginner")

    page_header(
        eyebrow="SAFETY & FAULT LABORATORY",
        title="Runtime Protection, Fault Injection & Safety Architecture",
        description=(
            "Test backend-supported fault and stress scenarios to observe AI locking, deployment cancellation, "
            "rollback, fallback, and hard protective trips."
        ),
    )

    st.markdown("""
    <div class="casgs-card">
        <div class="casgs-card-title">🛡️ Layered Safety Architecture (Not a Formal Hardware Guarantee)</div>
        <div class="casgs-card-body">
            <ul>
                <li><b>Layer 1 — Verification Gates (Pre-Deployment):</b> Gates 1–3 block unsafe, uncertain, or twin-failing gains before they reach the controller.</li>
                <li><b>Layer 2 — Gain Deployment Manager:</b> Enforces rate limits, verified transition paths, and bumpless transfer (&lt; 1e-8 A jump).</li>
                <li><b>Layer 3 — Deterministic Controller & Runtime Monitor:</b> Independent high-speed monitor watches voltage/current/oscillation and locks AI, rolls back, falls back, or trips converter gating.</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

    chosen_fault = st.selectbox("Select Supported Fault / Protection Scenario", list(FAULT_SCENARIOS.keys()), key="safety_fault_select")
    cfg = FAULT_SCENARIOS[chosen_fault]
    st.caption(cfg["desc"])

    if st.button("🛡️ Run Fault / Protection Test", type="primary", key="btn_run_fault"):
        try:
            with st.spinner("Executing protected simulation and runtime safety monitor..."):
                scenarios = {s.name: s for s, _ in get_final_scenarios()}
                if cfg["kind"] == "fault":
                    scen = replace(scenarios["Nominal Load Step"], duration=0.80, load_step_time=0.50, grid_sag_start=0.55, seed=2029)
                    base_res = simulate_protected(scen, gate3_result=None, initial_kp=STARTUP_KP, initial_ki=STARTUP_KI, safe_gain_path=REFINED_SAFE_GAIN_PATH)
                    fault_res = simulate_protected(
                        scen, gate3_result=None, initial_kp=STARTUP_KP, initial_ki=STARTUP_KI,
                        safe_gain_path=REFINED_SAFE_GAIN_PATH, fault_type=cfg["fault_type"], fault_time=0.40,
                    )
                    raw = {
                        "scenario": scen,
                        "approval": {"decision": "HOLD", "stage": "FAULT_TEST", "reason": f"Injected {cfg['fault_type']} at t=0.40s"},
                        "baseline": base_res,
                        "adaptive": fault_res,
                        "baseline_metrics": evaluate(base_res),
                        "adaptive_metrics": evaluate(fault_res),
                        "candidate_audit": pd.DataFrame(),
                        "replay_cases": pd.DataFrame(),
                        "deployment_log": pd.DataFrame(fault_res.get("deployment_log", [])),
                        "runtime_log": pd.DataFrame(fault_res.get("runtime_log", [])),
                        "gain_updates": 0,
                        "target_reached": False,
                        "iae_improvement_pct": None,
                        "real_time_eligible": False,
                        "conservative_age_s": 0.0,
                    }
                else:
                    scen = scenarios[cfg["scenario_name"]]
                    raw = run_dashboard_simulation(get_cached_pipeline(), scen, test_seed=2032)

                adapted = serialize_simulation_result(raw, experiment_id=new_experiment_id())
                st.session_state.safety_lab_result = {"raw": raw, "adapted": adapted, "highlight": cfg["highlight"], "label": chosen_fault}
        except Exception as exc:
            st.error(f"Fault simulation error: {exc}")

    lab_res = st.session_state.get("safety_lab_result")
    if lab_res is None:
        st.info("👆 Select a fault scenario above and click **Run Fault / Protection Test**.")
        return

    adapted = lab_res["adapted"]
    raw = lab_res["raw"]
    am = adapted["adaptive_metrics"]
    tripped = bool(am.get("tripped", False))
    state_str = adapted["adaptive"]["final_safety_state"]

    render_telemetry_grid([
        {"type": "status", "label": "Final Safety State", "value": state_str, "caption": lab_res["label"]},
        {"type": "status", "label": "AI Lock Status", "value": "LOCKED" if adapted["adaptive"]["ai_locked"] else "UNLOCKED", "caption": "Prevents further AI updates"},
        {"type": "status", "label": "Protective Trip", "value": "TRIPPED" if tripped else "NORMAL", "caption": f"Stop time: {adapted['timestamps']['simulation_actual_s']:.4f} s"},
        {"label": "Constraint Violations", "value": str(am.get("constraint_violations", 0)), "caption": "Soft band excursions"},
    ])

    if tripped:
        st.error(
            f"🚨 **Protective Trip Activated (`{state_str}`):** Simulation terminated early at `t = {adapted['timestamps']['simulation_actual_s']:.4f} s` "
            "to protect converter hardware. (Trip != uninterrupted operation.)"
        )
    else:
        st.success(f"✅ **Protection Contained Fault (`{state_str}`):** System completed the simulation without a hard trip.")

    playback = build_playback_frames(adapted, max_frames=220)
    render_3d_laboratory(
        {
            "scenario": adapted["scenario"],
            "approval": adapted["approval"],
            "specs": adapted["specs"],
            "gain_updates": adapted["gain_updates"],
            "playback": playback,
        },
        mode="plant",
        theme=theme,
        height=490,
        highlight_fault=lab_res["highlight"],
    )

    c1, c2 = st.columns([1.4, 1])
    with c1:
        section_heading("Voltage & Current Protection Response")
        render_chart(voltage_current_chart(raw["baseline"], raw["adaptive"], raw["scenario"]), height=400, key="safety_vc_chart")
    with c2:
        section_heading("Runtime Safety Event Timeline")
        event_timeline(raw["runtime_log"])

    if mode == "Engineering" and not raw["runtime_log"].empty:
        section_heading("Complete Runtime Safety Audit Log")
        st.dataframe(raw["runtime_log"], use_container_width=True, hide_index=True)
