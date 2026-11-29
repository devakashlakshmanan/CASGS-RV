"""Page 4: AI Decision Centre & 3D Safe Gain Region (Tasks 26–31)."""
import numpy as np
import pandas as pd
import streamlit as st

from casgs_rv.core.config import GATE2_CERTAINTY_THRESHOLD, REFINED_GP_MODEL_PATH
from casgs_rv.ai.candidate_selection import scenario_features
from casgs_rv.ai.gp_model import GPCostModel
from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.dashboard.utils import load_csv
from casgs_rv.dashboard.components import (
    page_header,
    render_telemetry_grid,
    replay_matrix,
    section_heading,
    verification_pipeline,
)
from casgs_rv.dashboard.charts import (
    certainty_gauge,
    render_chart,
    safe_region_3d_chart,
    safe_region_chart,
)


@st.cache_data(show_spinner=False)
def _compute_gp_surface(scen_json_key: str, scen_dict: dict) -> dict | None:
    try:
        gp = GPCostModel.load(REFINED_GP_MODEL_PATH)
        scen = DisturbanceScenario(
            name=str(scen_dict.get("name", "Surface")),
            initial_load=float(scen_dict.get("initial_load", 15000.0)),
            final_load=float(scen_dict.get("final_load", 22500.0)),
            load_step_time=float(scen_dict.get("load_step_time", 0.50)),
            load_ramp_time=float(scen_dict.get("load_ramp_time", 0.0)),
            grid_sag_pu=float(scen_dict.get("grid_sag_pu", 1.0)),
            grid_sag_start=float(scen_dict.get("grid_sag_start", 0.55)),
            grid_sag_duration=float(scen_dict.get("grid_sag_duration", 0.0)),
            noise_std=float(scen_dict.get("noise_std", 0.2)),
            sensor_delay=float(scen_dict.get("sensor_delay", 0.0)),
            capacitance=float(scen_dict.get("capacitance", 0.002)),
            duration=0.30,
        )
        sf = scenario_features(scen)
        kps = np.linspace(0.2, 2.8, 16)
        kis = np.linspace(40.0, 600.0, 16)
        rows = [{"kp": float(kp), "ki": float(ki), **sf} for ki in kis for kp in kps]
        pred = gp.predict(pd.DataFrame(rows))
        cost_grid = pred["predicted_cost"].to_numpy().reshape(len(kis), len(kps))
        unc_grid = pred["uncertainty_log"].to_numpy().reshape(len(kis), len(kps))
        return {"kp_grid": kps.tolist(), "ki_grid": kis.tolist(), "cost_grid": cost_grid.tolist(), "unc_grid": unc_grid.tolist()}
    except Exception:
        return None


def render_decision_centre_page():
    mode = st.session_state.get("user_mode", "Beginner")

    page_header(
        eyebrow="AI DECISION CENTRE & 3D GAIN SPACE",
        title="Supervisory AI Decision & Safe Gain Region Explorer",
        description=(
            "Understand why CASGS-RV approved or held a recommendation, inspect individual certainty scores, "
            "and explore the empirical 3D gain-cost landscape."
        ),
    )

    adapted = st.session_state.get("adapted_result")
    raw_data = st.session_state.get("simulation_result")

    if adapted is None or raw_data is None:
        st.info("👈 Run a simulation in **⚡ 3D Control Laboratory** first to inspect the AI Decision Centre.")
        # Still allow exploring the static 3D empirical safe gain region!
        safe_df = load_csv("safe_gains.csv")
        unsafe_df = load_csv("unsafe_gains.csv")
        if not safe_df.empty:
            section_heading("Empirical 3D Safe Gain Region (Offline Reference)")
            render_chart(safe_region_3d_chart(safe_df, unsafe_df), height=500, key="dec_static_3d")
        return

    app = adapted["approval"]
    expl = adapted["explanation"]
    scen = adapted["scenario"]
    audit = raw_data["candidate_audit"]

    # Plain-Language Decision Summary Card (Task 29 & 30)
    border_col = "var(--casgs-success)" if app["decision"] == "APPROVE" else "var(--casgs-warning)"
    st.markdown(f"""
    <div class="casgs-card" style="border-left: 4px solid {border_col};">
        <div class="casgs-card-title">🧠 AI Supervisory Decision: {app['decision']} (Stage: {app.get('stage', 'N/A')})</div>
        <div class="casgs-card-body">
            <p><b>What changed?</b> Scenario <b>{scen.get('name')}</b> ({float(scen.get('initial_load',0))/1000:.1f} → {float(scen.get('final_load',0))/1000:.1f} kW, Grid {float(scen.get('grid_sag_pu',1))*100:.0f}%, C={float(scen.get('capacitance',0.002))*1000:.2f} mF).</p>
            <p><b>Why was this decision made?</b> {expl['plain_summary']}</p>
            <p><b>Were controller gains updated?</b> {expl['protection_note']}</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    render_telemetry_grid([
        {"type": "status", "label": "Supervisory Decision", "value": app["decision"], "caption": f"Reason: {app.get('reason', 'N/A')}", "accent": app["decision"] == "APPROVE"},
        {"label": "Estimated Capacitance", "value": f"{app['estimated_capacitance_f']*1000:.3f}" if app.get("estimated_capacitance_f") else "N/A", "unit": "mF", "caption": f"RLS Converged: {app.get('rls_converged', False)}"},
        {"type": "status", "label": "Independent Validation", "value": "PASS" if app.get("independent_passed") else "NOT PASSED", "caption": "Secondary physical check"},
        {"label": "Gain Updates Applied", "value": str(adapted["gain_updates"]), "unit": "steps", "caption": "0 updates when held"},
    ])

    if audit.empty:
        st.warning("No GP candidates were evaluated because an upstream check (RLS or Independent Validation) did not pass.")
        return

    # Candidate Selector
    options = list(audit.index)
    selected_idx = st.selectbox(
        "Inspect Shortlisted GP Candidate",
        options,
        format_func=lambda idx: f"Rank #{audit.loc[idx].get('rank', idx+1)} — Kp={audit.loc[idx].get('proposed_kp', 0):.4f}, Ki={audit.loc[idx].get('proposed_ki', 0):.1f} ({audit.loc[idx].get('decision', 'N/A')})",
        key="dec_cand_select",
    )
    cand = audit.loc[selected_idx]

    section_heading("3-Gate Verification Pipeline")
    verification_pipeline(cand)

    if mode == "Engineering" or st.checkbox("Show Individual Gate 2 Certainty Gauges", value=(mode == "Engineering"), key="chk_dec_gauges"):
        g1, g2, g3, g4 = st.columns(4)
        with g1:
            render_chart(certainty_gauge(cand.get("gp_certainty"), "GP Certainty", GATE2_CERTAINTY_THRESHOLD), height=205, key="dg1")
        with g2:
            render_chart(certainty_gauge(cand.get("region_certainty"), "Region Certainty", GATE2_CERTAINTY_THRESHOLD), height=205, key="dg2")
        with g3:
            render_chart(certainty_gauge(cand.get("sensor_certainty"), "Sensor Certainty", GATE2_CERTAINTY_THRESHOLD), height=205, key="dg3")
        with g4:
            render_chart(certainty_gauge(cand.get("overall_certainty"), "Overall Certainty", GATE2_CERTAINTY_THRESHOLD), height=205, key="dg4")

    # Interactive 3D Safe Gain Region (Tasks 26–28)
    section_heading(
        "Interactive 3D Safe Gain Region & Trajectory",
        "Rotate and zoom to inspect empirically verified safe samples (teal), unsafe samples (red), GP surrogate surface, and actual gain trajectory.",
    )
    safe_df = load_csv("safe_gains.csv")
    unsafe_df = load_csv("unsafe_gains.csv")
    m1, m2 = st.columns([1, 1])
    viz_mode = m1.radio("3D Z-Axis Mode", ["Performance Cost", "GP Predictive Uncertainty"], horizontal=True, key="gain3d_mode")
    show_surf = m2.checkbox("Overlay Read-Only GP Surrogate Surface", value=(mode == "Engineering"), key="gain3d_surf")

    gp_surf = _compute_gp_surface(f"{scen.get('name')}_{scen.get('final_load')}", scen) if show_surf else None
    fig_3d = safe_region_3d_chart(
        safe_df,
        unsafe_df,
        candidate=cand.to_dict(),
        kp_history=adapted["adaptive"].get("kp_history"),
        ki_history=adapted["adaptive"].get("ki_history"),
        mode="uncertainty" if "Uncertainty" in viz_mode else "cost",
        gp_surface=gp_surf,
    )
    render_chart(fig_3d, height=500, key="dec_3d_gain")
    st.caption("⚠️ Empirical safe gain samples are verified on tested simulation scenarios only. Interpolation between samples is not automatically certified safe.")

    if mode == "Engineering":
        section_heading("2D Safe Gain Map & Gate 3 Replay Matrix")
        render_chart(safe_region_chart(safe_df, unsafe_df, candidate=cand), height=390, key="dec_2d_map")
        replay_df = raw_data.get("replay_cases", pd.DataFrame())
        if not replay_df.empty and "rank" in replay_df.columns:
            cand_replay = replay_df[replay_df["rank"] == cand.get("rank")]
        else:
            cand_replay = replay_df
        replay_matrix(cand_replay)

    # Filterable Candidate Audit Table (Task 31 — missing values displayed as Unavailable)
    section_heading("Candidate Evaluation Audit Table")
    filt = st.selectbox("Filter Candidates", ["All", "Approved / Passed", "Held", "Rejected"], key="dec_audit_filter")
    audit_disp = audit.copy()
    if filt == "Approved / Passed" and "decision" in audit_disp.columns:
        audit_disp = audit_disp[audit_disp["decision"].astype(str).str.upper().isin(["APPROVE", "PASS"])]
    elif filt == "Held" and "decision" in audit_disp.columns:
        audit_disp = audit_disp[audit_disp["decision"].astype(str).str.upper().eq("HOLD")]
    elif filt == "Rejected" and "decision" in audit_disp.columns:
        audit_disp = audit_disp[audit_disp["decision"].astype(str).str.upper().eq("REJECT")]

    audit_disp = audit_disp.fillna("Unavailable")
    st.dataframe(audit_disp, use_container_width=True, hide_index=True)
