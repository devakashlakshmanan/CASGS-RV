"""Page 2: Interactive 3D Control Laboratory (Tasks 10–17, 22–25, 36–37)."""
import json
from dataclasses import replace
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from casgs_rv.core.config import C_NOMINAL, STARTUP_KI, STARTUP_KP
from casgs_rv.plant.disturbances import DisturbanceScenario
from experiments.final_benchmark import get_final_scenarios
from casgs_rv.dashboard.utils import run_dashboard_simulation
from casgs_rv.dashboard.components import (
    event_timeline,
    page_header,
    render_telemetry_grid,
    section_heading,
)
from casgs_rv.dashboard.charts import (
    AMBER,
    BLUE,
    gain_transition_chart,
    render_chart,
    voltage_current_chart,
)
from casgs_rv.dashboard.services.playback_adapter import build_playback_frames
from casgs_rv.dashboard.services.simulation_adapter import (
    check_scenario_domain,
    serialize_simulation_result,
)
from casgs_rv.dashboard.services.state_manager import (
    get_cached_gp_bounds,
    get_cached_pipeline,
    new_experiment_id,
    store_new_experiment,
)
from casgs_rv.dashboard.scene3d.scene_component import render_3d_laboratory


def _build_presets() -> dict[str, dict]:
    presets = {}
    for scen, cat in get_final_scenarios():
        presets[scen.name] = {
            "name": scen.name,
            "initial_load": float(scen.initial_load),
            "final_load": float(scen.final_load),
            "load_step_time": 0.50,
            "load_ramp_time": float(scen.load_ramp_time),
            "grid_sag_pu": float(scen.grid_sag_pu),
            "grid_sag_start": 0.55,
            "grid_sag_duration": float(scen.grid_sag_duration),
            "noise_std": float(scen.noise_std),
            "sensor_delay": float(scen.sensor_delay),
            "capacitance": float(scen.capacitance),
            "scenario_seed": int(scen.seed),
            "test_seed": 2029,
            "duration": 0.80,
        }
    presets["Out-of-Domain Stress (36 kW)"] = {
        "name": "Out-of-Domain Stress (36 kW)",
        "initial_load": 15000.0,
        "final_load": 36000.0,
        "load_step_time": 0.50,
        "load_ramp_time": 0.0,
        "grid_sag_pu": 0.90,
        "grid_sag_start": 0.55,
        "grid_sag_duration": 0.10,
        "noise_std": 0.2,
        "sensor_delay": 0.0,
        "capacitance": C_NOMINAL,
        "scenario_seed": 2032,
        "test_seed": 2029,
        "duration": 0.80,
    }
    return presets


def render_lab3d_page():
    mode = st.session_state.get("user_mode", "Beginner")
    theme = st.session_state.get("ui_theme", "Light")

    page_header(
        eyebrow="INTERACTIVE 3D CONTROL LABORATORY",
        title="3D EV Charging & Operating-Condition Laboratory",
        description=(
            "Adjust charging demand or grid conditions, preview the disturbance profile, run the offline CASGS-RV simulation, "
            "and inspect synchronized 3D power & AI verification flows."
        ),
    )

    presets = _build_presets()
    preset_names = list(presets.keys())
    pending = dict(st.session_state.get("pending_scenario_params", presets[preset_names[0]]))

    # Preset selector & Reset
    p_col1, p_col2 = st.columns([3, 1])
    with p_col1:
        cur_name = pending.get("name", preset_names[0])
        idx = preset_names.index(cur_name) if cur_name in preset_names else 0
        chosen_preset = st.selectbox("Operating-Condition Preset", preset_names, index=idx, key="lab_preset_select")
    with p_col2:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if st.button("↺ Load Preset / Reset", use_container_width=True, key="btn_load_preset"):
            st.session_state.pending_scenario_params = dict(presets[chosen_preset])
            st.session_state.inputs_dirty = True
            st.rerun()

    # If user picked a different preset from dropdown, sync pending values cleanly
    if chosen_preset != pending.get("name") and not st.session_state.get("inputs_dirty", False):
        pending = dict(presets[chosen_preset])
        st.session_state.pending_scenario_params = pending

    # Simplified Beginner Controls (Task 14)
    c1, c2, c3 = st.columns(3)
    with c1:
        init_kw = st.slider("Initial Charging Demand (kW)", 0.0, 40.0, float(pending["initial_load"]) / 1000.0, 0.5, key="sl_init_kw")
        final_kw = st.slider("Target Charging Demand (kW)", 0.0, 40.0, float(pending["final_load"]) / 1000.0, 0.5, key="sl_final_kw")
    with c2:
        sag_pct = st.slider("Grid Voltage Reduction (%)", 0.0, 40.0, round((1.0 - float(pending["grid_sag_pu"])) * 100.0, 1), 1.0, key="sl_sag_pct")
        cap_mf = st.slider("DC-Link Capacitance (mF)", 1.0, 3.0, float(pending["capacitance"]) * 1000.0, 0.1, key="sl_cap_mf")
    with c3:
        noise_v = st.slider("Sensor Noise Std (V)", 0.0, 5.0, float(pending["noise_std"]), 0.1, key="sl_noise_v")
        delay_ms = st.slider("Sensor Delay (ms)", 0.0, 5.0, float(pending["sensor_delay"]) * 1000.0, 0.1, key="sl_delay_ms")

    pending["initial_load"] = init_kw * 1000.0
    pending["final_load"] = final_kw * 1000.0
    pending["grid_sag_pu"] = round(1.0 - sag_pct / 100.0, 4)
    pending["capacitance"] = cap_mf / 1000.0
    pending["noise_std"] = noise_v
    pending["sensor_delay"] = delay_ms / 1000.0
    if sag_pct > 0 and pending["grid_sag_duration"] <= 0:
        pending["grid_sag_duration"] = 0.10

    # Advanced Settings (Task 15)
    with st.expander("⚙️ Advanced Settings (Timing, Seeds & Duration)", expanded=(mode == "Engineering")):
        a1, a2, a3, a4 = st.columns(4)
        pending["name"] = a1.text_input("Scenario Name", value=str(pending["name"]), key="adv_name")
        pending["load_step_time"] = a2.number_input("Load Step Time (s)", 0.05, 1.50, float(pending["load_step_time"]), 0.05, key="adv_step_t")
        pending["load_ramp_time"] = a3.number_input("Load Ramp Duration (s)", 0.0, 0.50, float(pending["load_ramp_time"]), 0.01, key="adv_ramp_t")
        pending["duration"] = a4.number_input("Simulation Duration (s)", 0.20, 2.00, float(pending["duration"]), 0.10, key="adv_dur")

        b1, b2, b3, b4 = st.columns(4)
        pending["grid_sag_start"] = b1.number_input("Grid Sag Start (s)", 0.05, 1.50, float(pending["grid_sag_start"]), 0.05, key="adv_sag_s")
        pending["grid_sag_duration"] = b2.number_input("Grid Sag Duration (s)", 0.0, 0.50, float(pending["grid_sag_duration"]), 0.05, key="adv_sag_d")
        pending["scenario_seed"] = int(b3.number_input("Scenario Seed", 0, 999999, int(pending["scenario_seed"]), 1, key="adv_sseed"))
        pending["test_seed"] = int(b4.number_input("Evaluation Test Seed", 0, 999999, int(pending["test_seed"]), 1, key="adv_tseed"))

    st.session_state.pending_scenario_params = pending

    # Pre-Simulation Validation & Profile Preview (Task 17)
    gp_bounds = get_cached_gp_bounds()
    dom_info = check_scenario_domain(pending, gp_bounds)

    if not dom_info["in_gp_domain"]:
        st.warning(
            f"⚠️ **Out-of-Domain Inputs Detected:** `{', '.join(dom_info['out_of_domain_fields'])}` lie outside the GP training domain. "
            "CASGS-RV will not silently clamp these inputs and is expected to withhold AI approval."
        )
    elif dom_info["is_stress_condition"]:
        st.warning("⚠️ **Extreme Stress Condition:** Combined high power and grid sag may breach hardware limits.")

    for w in dom_info["warnings"]:
        st.caption(f"• {w}")

    with st.expander("👁️ Pre-Simulation Disturbance Preview (Pending Inputs)", expanded=False):
        t_prev = np.linspace(0, pending["duration"], 120)
        l_prev = np.where(t_prev >= pending["load_step_time"], pending["final_load"] / 1000.0, pending["initial_load"] / 1000.0)
        g_prev = np.where(
            (pending["grid_sag_duration"] > 0)
            & (t_prev >= pending["grid_sag_start"])
            & (t_prev <= pending["grid_sag_start"] + pending["grid_sag_duration"]),
            pending["grid_sag_pu"],
            1.0,
        )
        p1, p2 = st.columns(2)
        with p1:
            fig_pl = go.Figure(go.Scatter(x=t_prev, y=l_prev, line=dict(color=BLUE, width=2.2), name="Pending Load"))
            fig_pl.update_layout(title="Proposed Load Demand Profile (kW)", xaxis_title="Time (s)", yaxis_title="kW")
            render_chart(fig_pl, height=220, key="prev_load_chart")
        with p2:
            fig_pg = go.Figure(go.Scatter(x=t_prev, y=g_prev, line=dict(color=AMBER, width=2.2), name="Pending Grid"))
            fig_pg.update_layout(title="Proposed Grid Voltage Profile (p.u.)", xaxis_title="Time (s)", yaxis_title="p.u.")
            render_chart(fig_pg, height=220, key="prev_grid_chart")

    run_clicked = st.button("⚡ Apply Inputs & Run Simulation", type="primary", use_container_width=True, key="btn_apply_run")
    if run_clicked:
        if not dom_info["physically_valid"]:
            st.error("Invalid physical inputs: load must be >= 0 and capacitance/grid voltage must be > 0.")
        else:
            scen_obj = DisturbanceScenario(
                name=pending["name"],
                initial_load=float(pending["initial_load"]),
                final_load=float(pending["final_load"]),
                load_step_time=float(pending["load_step_time"]),
                load_ramp_time=float(pending["load_ramp_time"]),
                grid_sag_pu=float(pending["grid_sag_pu"]),
                grid_sag_start=float(pending["grid_sag_start"]),
                grid_sag_duration=float(pending["grid_sag_duration"]),
                noise_std=float(pending["noise_std"]),
                sensor_delay=float(pending["sensor_delay"]),
                capacitance=float(pending["capacitance"]),
                duration=float(pending["duration"]),
                seed=int(pending["scenario_seed"]),
            )
            try:
                with st.spinner("Running offline AI approval (RLS → IV → GP → Gates 1–3) and closed-loop plant simulation..."):
                    pipeline = get_cached_pipeline()
                    raw = run_dashboard_simulation(pipeline, scen_obj, test_seed=int(pending["test_seed"]))
                    adapted = serialize_simulation_result(raw, experiment_id=new_experiment_id())
                    store_new_experiment(raw, adapted)
                st.success("Simulation & verification completed. Use the 3D scene and playback bar below to inspect results.")
            except Exception as exc:
                st.error(f"Simulation failed: {exc}")

    adapted = st.session_state.get("adapted_result")
    raw_data = st.session_state.get("simulation_result")

    # Prepare 3D Scene Payload (works both before and after simulation)
    if adapted is not None:
        playback = build_playback_frames(adapted, max_frames=240)
        scene_payload = {
            "scenario": adapted["scenario"],
            "approval": adapted["approval"],
            "specs": adapted["specs"],
            "gain_updates": adapted["gain_updates"],
            "playback": playback,
        }
    else:
        scene_payload = {
            "scenario": pending,
            "approval": {"decision": "PENDING"},
            "specs": {
                "p_rated_w": 30000.0, "v_ref_v": 800.0, "c_nominal_f": C_NOMINAL,
                "i_max_a": 45.0, "startup_kp": STARTUP_KP, "startup_ki": STARTUP_KI,
            },
            "gain_updates": 0,
            "playback": {"count": 0, "time": []},
        }

    section_heading(
        "Interactive 3D EV Charging & Control Environment",
        "Rotate, zoom, click any module to inspect live telemetry, and scrub the recorded simulation playback.",
    )
    render_3d_laboratory(scene_payload, mode="plant", theme=theme, height=580)

    if adapted is None:
        st.info("👆 Configure an operating condition above and click **Apply Inputs & Run Simulation** to generate live telemetry.")
        return

    # Simplified Experiment Result Summary (Task 36)
    app = adapted["approval"]
    expl = adapted["explanation"]
    am = adapted["adaptive_metrics"]
    bm = adapted["baseline_metrics"]
    iae_txt = f"{adapted['iae_improvement_pct']:.2f}%" if adapted.get("iae_improvement_pct") is not None else "N/A"

    render_telemetry_grid([
        {"type": "status", "label": "AI Decision", "value": app["decision"], "caption": f"Stage: {app.get('stage')}", "accent": app["decision"] == "APPROVE"},
        {"label": "IAE Improvement", "value": iae_txt, "caption": "Offline simulation vs Startup PI", "accent": True},
        {"label": "Gain Updates", "value": str(adapted["gain_updates"]), "unit": "steps", "caption": "Rate-limited bumpless updates"},
        {"type": "status", "label": "Runtime State", "value": adapted["adaptive"]["final_safety_state"], "caption": f"Tripped: {am.get('tripped', False)}"},
        {"label": "Approval Compute", "value": f"{adapted['timestamps']['approval_computation_s']:.2f}" if adapted["timestamps"]["approval_computation_s"] is not None else "N/A", "unit": "s", "caption": "Offline verification latency"},
        {"type": "status", "label": "Strict RT Eligible", "value": "ELIGIBLE" if adapted["real_time_eligible"] else "INELIGIBLE", "caption": f"Age: {adapted['conservative_age_s']:.3f} s (> 5 ms)"},
    ])

    if app["decision"] == "APPROVE":
        st.success(f"✅ **Offline Approval Granted:** {expl['plain_summary']} {expl['protection_note']}")
    else:
        st.warning(f"⏸️ **AI Recommendation Held:** {expl['plain_summary']} {expl['protection_note']}")

    # Previous Experiment Comparison (Task 25)
    prev = st.session_state.get("previous_adapted_result")
    if prev is not None and prev["experiment_id"] != adapted["experiment_id"]:
        with st.expander("🔁 Compare With Previous Experiment", expanded=False):
            comp_df = pd.DataFrame([
                {
                    "Run": "Previous",
                    "Scenario": prev["scenario"].get("name"),
                    "Decision": prev["approval"].get("decision"),
                    "Gain Updates": prev["gain_updates"],
                    "IAE Imp (%)": prev.get("iae_improvement_pct"),
                    "Tripped": prev["adaptive_metrics"].get("tripped"),
                },
                {
                    "Run": "Current",
                    "Scenario": adapted["scenario"].get("name"),
                    "Decision": app.get("decision"),
                    "Gain Updates": adapted["gain_updates"],
                    "IAE Imp (%)": adapted.get("iae_improvement_pct"),
                    "Tripped": am.get("tripped"),
                },
            ])
            st.dataframe(comp_df, use_container_width=True, hide_index=True)

    # Detailed Engineering Waveforms & Export (Task 37)
    if mode == "Engineering" or st.checkbox("Show Detailed Waveforms & Exports", value=(mode == "Engineering"), key="chk_lab_details"):
        tab1, tab2, tab3, tab4 = st.tabs(["📈 Voltage & Current", "🎛️ Gain Transition", "🛡️ Runtime Events", "📥 Export Results"])
        with tab1:
            render_chart(voltage_current_chart(raw_data["baseline"], raw_data["adaptive"], raw_data["scenario"]), height=440, key="lab_vc_chart")
        with tab2:
            render_chart(gain_transition_chart(raw_data["adaptive"]), height=350, key="lab_gain_chart")
            if not raw_data["deployment_log"].empty:
                st.dataframe(raw_data["deployment_log"], use_container_width=True, hide_index=True)
        with tab3:
            event_timeline(raw_data["runtime_log"])
            if not raw_data["runtime_log"].empty:
                st.dataframe(raw_data["runtime_log"], use_container_width=True, hide_index=True)
        with tab4:
            export_bundle = json.dumps({
                "experiment_id": adapted["experiment_id"],
                "scenario": adapted["scenario"],
                "approval": adapted["approval"],
                "baseline_metrics": bm,
                "adaptive_metrics": am,
                "iae_improvement_pct": adapted["iae_improvement_pct"],
                "real_time_eligible": adapted["real_time_eligible"],
            }, indent=2)
            st.download_button("📥 Download Experiment Summary (JSON)", data=export_bundle, file_name=f"casgs_experiment_{adapted['experiment_id']}.json", mime="application/json")
            if not raw_data["candidate_audit"].empty:
                st.download_button("📥 Download Candidate Audit (CSV)", data=raw_data["candidate_audit"].to_csv(index=False), file_name="candidate_audit.csv", mime="text/csv")
