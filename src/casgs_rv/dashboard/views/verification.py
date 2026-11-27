import streamlit as st
import numpy as np
import pandas as pd

from casgs_rv.core.config import C_NOMINAL, GATE2_CERTAINTY_THRESHOLD
from casgs_rv.dashboard.utils import load_csv
from casgs_rv.dashboard.components import (
    page_header,
    render_telemetry_grid,
    section_heading,
    verification_pipeline,
    replay_matrix
)
from casgs_rv.dashboard.charts import (
    render_chart,
    certainty_gauge,
    safe_region_chart
)


def format_num(val, digits=4):
    try:
        f = float(val)
        if np.isfinite(f):
            return f"{f:.{digits}f}"
    except (TypeError, ValueError):
        pass
    return "N/A"


def format_pct(val):
    s = format_num(val, 2)
    return s + "%" if s != "N/A" else "N/A"


def show_table(df):
    if df.empty:
        st.info("No records available.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)


def show_download(df, filename):
    if not df.empty:
        st.download_button(
            label=f"Download {filename}",
            data=df.to_csv(index=False),
            file_name=filename,
            mime="text/csv",
            key=f"dl_ver_{filename.replace('.', '_')}"
        )


def render_verification_page():
    page_header(
        eyebrow="VERIFICATION INTELLIGENCE",
        title="Sequential 3-Gate AI Verification Pipeline",
        description="Inspect Gaussian Process AI gain recommendations through Empirical Safe Region (Gate 1), Certainty Assessment (Gate 2), and Digital Twin Replay (Gate 3)."
    )

    data = st.session_state.get("simulation_result")

    if data is None:
        st.info("👈 No simulation has been run yet. Please navigate to 'Plant Simulation', run a scenario, and return here to inspect candidate verification telemetry.")
        return

    approval = data["approval"]
    audit = data["candidate_audit"]
    scenario = data["scenario"]

    # Top Telemetry Grid
    render_telemetry_grid([
        {
            "type": "status",
            "label": "Autonomous Decision",
            "value": approval["decision"],
            "caption": f"Stage: {approval.get('stage', 'N/A')}",
            "accent": approval["decision"] == "APPROVE"
        },
        {
            "label": "Candidates Evaluated",
            "value": str(approval.get("candidates_evaluated", len(audit))),
            "unit": "candidates",
            "caption": "Shortlisted by GP cost model"
        },
        {
            "label": "Execution Latency",
            "value": format_num(approval.get("execution_time_s"), 3),
            "unit": "s",
            "caption": "Replay verification compute time"
        },
        {
            "label": "Primary Decision Reason",
            "value": approval.get("reason", "N/A"),
            "caption": "Limiting gate or factor"
        }
    ])

    section_heading(
        "Capacitance Estimation & Independent Validation",
        "Real-time Recursive Least Squares (RLS) estimator output verified against independent temporal validation window."
    )

    est_c = approval.get("estimated_capacitance_f")
    c_str = f"{est_c * 1000:.3f}" if est_c is not None else "N/A"
    res_str = format_num(approval.get("independent_residual"), 6)
    fresh_str = "Screening Passed" if data["real_time_eligible"] else "Ineligible (Stale)"

    render_telemetry_grid([
        {
            "label": "Estimated Capacitance",
            "value": c_str,
            "unit": "mF",
            "caption": f"Nominal: {C_NOMINAL*1000:g} mF",
            "accent": True
        },
        {
            "type": "status",
            "label": "RLS Convergence",
            "value": "CONVERGED" if approval.get("rls_converged", False) else "UNCONVERGED",
            "caption": "Covariance trace stability"
        },
        {
            "type": "status",
            "label": "Independent Validation",
            "value": "PASS" if approval.get("independent_passed", False) else "NOT PASSED",
            "caption": "Secondary physical model check"
        },
        {
            "label": "Normalized Residual",
            "value": res_str,
            "caption": "Independent validation error"
        },
        {
            "label": "Estimate Age",
            "value": format_num(data["conservative_age_s"], 4),
            "unit": "s",
            "caption": f"Status: {fresh_str}"
        }
    ])

    section_heading(
        "Candidate Gain Inspection & Gate Telemetry",
        "Select an individual shortlisted candidate from the Gaussian Process optimizer to inspect gate decisions."
    )

    if audit.empty:
        st.warning("No candidate records were generated. Check decision stage and RLS convergence above.")
        return

    options = list(audit.index)
    selected_idx = st.selectbox(
        "Select Candidate to Inspect",
        options,
        format_func=lambda idx: f"Candidate Rank {audit.loc[idx].get('rank', idx + 1)} — Proposed Kp={audit.loc[idx].get('proposed_kp', 0):.4f}, Ki={audit.loc[idx].get('proposed_ki', 0):.1f} (Decision: {audit.loc[idx].get('decision', 'N/A')})",
        key="candidate_inspect_select"
    )

    candidate = audit.loc[selected_idx]

    render_telemetry_grid([
        {
            "label": "Candidate Rank",
            "value": f"#{candidate.get('rank', selected_idx + 1)}",
            "caption": f"Status: {candidate.get('decision', 'N/A')}",
            "accent": candidate.get("decision") in ["APPROVE", "PASS"]
        },
        {
            "label": "Proposed Kp",
            "value": format_num(candidate.get("proposed_kp"), 4),
            "caption": f"Verified: {format_num(candidate.get('verified_kp', candidate.get('proposed_kp')), 4)}"
        },
        {
            "label": "Proposed Ki",
            "value": format_num(candidate.get("proposed_ki"), 2),
            "caption": f"Verified: {format_num(candidate.get('verified_ki', candidate.get('proposed_ki')), 2)}"
        },
        {
            "label": "Predicted Cost (GP)",
            "value": format_num(candidate.get("predicted_cost"), 4),
            "caption": "Surrogate objective value"
        },
        {
            "label": "Uncertainty (log-std)",
            "value": format_num(candidate.get("uncertainty_log"), 4),
            "caption": "GP epistemic variance"
        }
    ])

    section_heading("Sequential 3-Gate Verification Pipeline")
    verification_pipeline(candidate)

    section_heading(
        "Certainty Assessment Gauges (Gate 2)",
        f"Multi-factor certainty heuristics evaluated against configured threshold ({GATE2_CERTAINTY_THRESHOLD*100:.0f}%). Certainty scores are heuristic indicators, not formal probabilities of stability."
    )

    g_col1, g_col2, g_col3, g_col4 = st.columns(4)
    with g_col1:
        fig_gp = certainty_gauge(candidate.get("gp_certainty"), "GP Certainty", threshold=GATE2_CERTAINTY_THRESHOLD)
        render_chart(fig_gp, height=210)
    with g_col2:
        fig_reg = certainty_gauge(candidate.get("region_certainty"), "Region Certainty", threshold=GATE2_CERTAINTY_THRESHOLD)
        render_chart(fig_reg, height=210)
    with g_col3:
        fig_sens = certainty_gauge(candidate.get("sensor_certainty"), "Sensor Certainty", threshold=GATE2_CERTAINTY_THRESHOLD)
        render_chart(fig_sens, height=210)
    with g_col4:
        fig_ovr = certainty_gauge(candidate.get("overall_certainty"), "Overall Certainty", threshold=GATE2_CERTAINTY_THRESHOLD)
        render_chart(fig_ovr, height=210)

    section_heading(
        "Empirical Safe Region & Candidate Gain Map",
        "2D gain parameter space showing verified safe samples (teal), rejected offline samples (red), Startup PI baseline (blue square), and candidate point."
    )

    safe_gains_df = load_csv("safe_gains.csv")
    unsafe_gains_df = load_csv("unsafe_gains.csv")
    fig_map = safe_region_chart(safe_gains_df, unsafe_gains_df, candidate=candidate)
    render_chart(fig_map, height=410)
    st.caption("ℹ️ Note: The empirical safe region is established via Latin Hypercube Sampling and simulation verification. Intervening gain regions are not formally certified.")

    section_heading(
        "Digital Twin Robust Replay Matrix (Gate 3)",
        "9-case robustness test evaluated across 3 capacitance variations (-10%, 0%, +10%) and 3 disturbance noise seeds."
    )

    replay_df = data.get("replay_cases", pd.DataFrame())
    if not replay_df.empty and "rank" in replay_df.columns:
        cand_rank = candidate.get("rank")
        cand_replay = replay_df.loc[replay_df["rank"] == cand_rank] if cand_rank is not None else replay_df
    else:
        cand_replay = replay_df

    passed_cases_val = candidate.get("passed_cases", len(cand_replay[cand_replay["passed"] == True]) if not cand_replay.empty and "passed" in cand_replay.columns else 0)
    total_cases_val = candidate.get("total_cases", len(cand_replay) if not cand_replay.empty else 0)

    render_telemetry_grid([
        {
            "label": "Twin RMSE",
            "value": format_num(candidate.get("twin_rmse_v"), 4),
            "unit": "V",
            "caption": "Replay tracking accuracy"
        },
        {
            "label": "Passed Replay Cases",
            "value": f"{passed_cases_val} / {total_cases_val}",
            "caption": "Robustness threshold"
        },
        {
            "label": "Worst Improvement",
            "value": format_pct(candidate.get("worst_improvement_pct")),
            "caption": "Worst-case scenario improvement"
        },
        {
            "label": "Mean Improvement",
            "value": format_pct(candidate.get("mean_improvement_pct")),
            "caption": "Average across 9 replay cases",
            "accent": True
        }
    ])

    replay_matrix(cand_replay)

    section_heading("Robustness Replay Cases Audit Table")
    show_table(cand_replay)
    show_download(cand_replay, "replay_cases_audit.csv")

    section_heading("Complete Candidate Evaluation Audit")
    show_table(audit)
    show_download(audit, "dashboard_candidate_audit.csv")
