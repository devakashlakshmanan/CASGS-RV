import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from casgs_rv.core.config import STARTUP_KP, STARTUP_KI
from casgs_rv.pipeline.autonomous_approval import AutonomousApprovalPipeline
from experiments.final_benchmark import get_final_scenarios
from casgs_rv.dashboard.utils import run_dashboard_simulation
from casgs_rv.dashboard.components import (
    page_header,
    render_telemetry_grid,
    section_heading,
    event_timeline
)
from casgs_rv.dashboard.charts import (
    render_chart,
    voltage_current_chart,
    gain_transition_chart,
    BLUE,
    AMBER
)


def get_pipeline():
    if "approval_pipeline" not in st.session_state:
        st.session_state.approval_pipeline = AutonomousApprovalPipeline()
    return st.session_state.approval_pipeline


def format_num(val, digits=2):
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
            key=f"dl_sim_{filename.replace('.', '_')}"
        )


def render_simulation_page():
    page_header(
        eyebrow="PLANT MONITORING & SIMULATION",
        title="Closed-Loop Dynamic Simulation",
        description="Evaluate baseline Startup PI vs autonomous CASGS-RV deployment with bumpless rate-limited gain transition and runtime safety."
    )

    scenarios = {
        scenario.name: scenario
        for scenario, category
        in get_final_scenarios()
    }

    with st.form("simulation_configuration_form"):
        c1, c2 = st.columns([2, 1])

        selected = c1.selectbox(
            "Disturbance Scenario",
            list(scenarios.keys()),
            key="sim_scenario_select"
        )

        seed = c2.number_input(
            "Subsequent Test Noise Seed",
            min_value=0,
            max_value=999999,
            value=2029,
            step=1,
            key="sim_seed_input"
        )

        scenario_obj = scenarios[selected]
        sag_pct = (1.0 - scenario_obj.grid_sag_pu) * 100

        st.caption(
            f"Scenario Configuration: Initial Load = {scenario_obj.initial_load/1000:.1f} kW → Final Load = {scenario_obj.final_load/1000:.1f} kW | "
            f"Step Time = {scenario_obj.load_step_time:.2f} s | Grid Sag = {sag_pct:.0f}% | "
            f"Capacitance = {scenario_obj.capacitance*1000:.2f} mF | Noise Std = {scenario_obj.noise_std:.2f} V"
        )

        submitted = st.form_submit_button(
            "⚡ Run CASGS-RV Simulation",
            type="primary"
        )

    if submitted:
        st.session_state.pop("simulation_result", None)

        try:
            with st.spinner("Executing AI recommendation, sequential gate verification, digital twin replay, and closed-loop plant simulation..."):
                pipeline = get_pipeline()
                st.session_state.simulation_result = run_dashboard_simulation(
                    pipeline,
                    scenarios[selected],
                    int(seed)
                )
            st.success("Simulation and dynamic verification completed successfully.")
        except Exception as exc:
            st.error("Simulation execution encountered an error.")
            st.exception(exc)

    data = st.session_state.get("simulation_result")

    if data is None:
        st.info("👈 Select an operational disturbance scenario above and click 'Run CASGS-RV Simulation' to execute the dynamic pipeline.")
    else:
        scenario = data["scenario"]
        approval = data["approval"]
        baseline = data["baseline"]
        adaptive = data["adaptive"]
        bm = data["baseline_metrics"]
        am = data["adaptive_metrics"]

        iae_imp_text = format_pct(data["iae_improvement_pct"]) if pd.notna(data["iae_improvement_pct"]) else "N/A"
        exec_time = format_num(approval.get("execution_time_s"), 2)

        # 6-Card Responsive Grid (Reflows to 3 cols x 2 rows on laptops — zero text wrapping)
        render_telemetry_grid([
            {
                "type": "status",
                "label": "AI Approval Decision",
                "value": approval["decision"],
                "caption": f"Stage: {approval.get('stage', 'N/A')}",
                "accent": approval["decision"] == "APPROVE"
            },
            {
                "type": "metric",
                "label": "IAE Improvement",
                "value": iae_imp_text,
                "caption": "Relative to Verified Startup PI",
                "accent": True
            },
            {
                "type": "metric",
                "label": "Gain Updates",
                "value": str(data["gain_updates"]),
                "unit": "steps",
                "caption": "Bumpless rate-limited transitions"
            },
            {
                "type": "status",
                "label": "Runtime State",
                "value": adaptive["final_safety_state"],
                "caption": f"Tripped: {adaptive['tripped']}"
            },
            {
                "type": "metric",
                "label": "Execution Latency",
                "value": exec_time,
                "unit": "s",
                "caption": "Verification compute time"
            },
            {
                "type": "status",
                "label": "Real-Time Eligibility",
                "value": "ELIGIBLE" if data["real_time_eligible"] else "INELIGIBLE",
                "caption": f"Age: {data['conservative_age_s']:.3f} s"
            }
        ])

        if approval["decision"] == "APPROVE":
            st.success("✅ **Autonomous Approval Granted:** Gate 3 twin replay verified candidate with robust cost improvement. Deployment initiated at t = 0.10s.")
        else:
            st.warning(f"⚠️ **AI Recommendation Placed on HOLD:** Reason: {approval.get('reason', 'Verification threshold not satisfied')}. System safely retained verified startup gains.")

        if adaptive["tripped"]:
            st.error("🚨 **Protective Trip Activated:** DC-link voltage breached the hard protection boundary (720–880 V). Converter gating shut down safely.")

        if not data["real_time_eligible"]:
            st.info("ℹ️ **Freshness Screening Note:** Replay execution time exceeded the conservative 5 ms freshness limit. The gain transition shown is an offline simulation experiment.")

        tab1, tab2, tab3, tab4 = st.tabs([
            "📈 Waveforms & Transients",
            "🎛️ Bumpless Gain Deployment",
            "🛡️ Runtime Safety & Protection",
            "📊 Paired Performance Diagnostics"
        ])

        with tab1:
            section_heading(
                "DC-Link Voltage & Converter Current Telemetry",
                "High-resolution response comparing Startup PI (grey) vs CASGS-RV (teal) with soft regulation (760–840V) and hard trip (720–880V) limits."
            )

            fig_vc = voltage_current_chart(baseline, adaptive, scenario)
            render_chart(fig_vc, height=460)

            c1, c2 = st.columns(2)
            with c1:
                fig_load = go.Figure(
                    go.Scatter(
                        x=adaptive["time"],
                        y=np.asarray(adaptive["load"]) / 1000,
                        name="Load Demand",
                        line=dict(color=BLUE, width=2.2),
                        hovertemplate="%{y:.2f} kW<extra></extra>"
                    )
                )
                fig_load.update_layout(
                    title="Actual Load Profile (kW)",
                    xaxis_title="Time (s)",
                    yaxis_title="Power (kW)",
                    height=260
                )
                render_chart(fig_load, height=260)

            with c2:
                fig_grid = go.Figure(
                    go.Scatter(
                        x=adaptive["time"],
                        y=adaptive["grid"],
                        name="Grid Voltage",
                        line=dict(color=AMBER, width=2.2),
                        hovertemplate="%{y:.3f} p.u.<extra></extra>"
                    )
                )
                fig_grid.update_layout(
                    title="Grid Voltage Profile (p.u.)",
                    xaxis_title="Time (s)",
                    yaxis_title="Grid Voltage (p.u.)",
                    height=260
                )
                render_chart(fig_grid, height=260)

        with tab2:
            section_heading(
                "Rate-Limited Bumpless Gain Deployment",
                "Controller gain trajectory showing bounded delta updates to eliminate control output jumps upon AI approval."
            )

            initial_kp = baseline["kp_history"][0] if len(baseline["kp_history"]) > 0 else STARTUP_KP
            initial_ki = baseline["ki_history"][0] if len(baseline["ki_history"]) > 0 else STARTUP_KI
            final_kp = adaptive["kp_history"][-1] if len(adaptive["kp_history"]) > 0 else initial_kp
            final_ki = adaptive["ki_history"][-1] if len(adaptive["ki_history"]) > 0 else initial_ki

            target_kp_val = approval.get("approved_kp", final_kp)
            target_ki_val = approval.get("approved_ki", final_ki)

            render_telemetry_grid([
                {
                    "label": "Initial Kp / Ki",
                    "value": f"{initial_kp:.3f} / {initial_ki:.1f}",
                    "caption": "Safe Startup Baseline gains"
                },
                {
                    "label": "Target Kp / Ki",
                    "value": f"{target_kp_val:.3f} / {target_ki_val:.1f}" if approval["decision"] == "APPROVE" else "N/A (HOLD)",
                    "caption": "Approved target setpoint",
                    "accent": approval["decision"] == "APPROVE"
                },
                {
                    "label": "Final Active Kp / Ki",
                    "value": f"{final_kp:.3f} / {final_ki:.1f}",
                    "caption": "Controller state at t = end"
                },
                {
                    "type": "status",
                    "label": "Target Reached",
                    "value": "TRUE" if data["target_reached"] else "FALSE",
                    "caption": "Ramped smoothly within budget"
                }
            ])

            fig_gain = gain_transition_chart(adaptive)
            render_chart(fig_gain, height=360)

            section_heading("Gain Deployment Event Log", "Detailed step-by-step gain transition records.")
            show_table(data["deployment_log"])
            show_download(data["deployment_log"], "gain_deployment_log.csv")

        with tab3:
            section_heading(
                "Runtime Safety Monitoring and State Events",
                "Multi-tiered protection layer executing continuous voltage anomaly detection, rollback, fallback, and hard trip enforcement."
            )

            c1, c2 = st.columns([1, 2])
            with c1:
                st.markdown(f"""
                <div class="casgs-card">
                    <div class="casgs-card-title">🛡️ Protection Status</div>
                    <div class="casgs-card-body">
                        <div style="margin-bottom:8px;">Current State: <b>{adaptive['final_safety_state']}</b></div>
                        <div style="margin-bottom:8px;">AI Locked: <b>{adaptive.get('ai_locked', False)}</b></div>
                        <div style="margin-bottom:8px;">Trip Status: <b>{'TRIPPED' if adaptive['tripped'] else 'NORMAL'}</b></div>
                        <div>Total Gain Updates: <b>{data['gain_updates']}</b></div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

            with c2:
                section_heading("Recorded State Timeline", "Sequential runtime events and guard actions.")
                event_timeline(data["runtime_log"])

            section_heading("Complete Runtime Safety Audit Log")
            show_table(data["runtime_log"])
            show_download(data["runtime_log"], "runtime_safety_log.csv")

        with tab4:
            section_heading(
                "Paired Performance Diagnostic Metrics",
                "Direct numerical comparison between Verified Startup PI and CASGS-RV under identical disturbance."
            )

            rows = [
                {"Metric": "Integral Absolute Error (IAE)", "Startup PI": format_num(bm.get("iae"), 4), "CASGS-RV": format_num(am.get("iae"), 4)},
                {"Metric": "Settling Time (ms)", "Startup PI": format_num(bm.get("settling_time_ms"), 2), "CASGS-RV": format_num(am.get("settling_time_ms"), 2)},
                {"Metric": "Voltage Overshoot (V)", "Startup PI": format_num(bm.get("overshoot_v"), 2), "CASGS-RV": format_num(am.get("overshoot_v"), 2)},
                {"Metric": "Voltage Undershoot (V)", "Startup PI": format_num(bm.get("undershoot_v"), 2), "CASGS-RV": format_num(am.get("undershoot_v"), 2)},
                {"Metric": "Max Voltage Deviation (V)", "Startup PI": format_num(bm.get("max_deviation_v"), 2), "CASGS-RV": format_num(am.get("max_deviation_v"), 2)},
                {"Metric": "Peak Current (A)", "Startup PI": format_num(bm.get("peak_current_a"), 2), "CASGS-RV": format_num(am.get("peak_current_a"), 2)},
                {"Metric": "Constraint Violations", "Startup PI": str(bm.get("constraint_violations", 0)), "CASGS-RV": str(am.get("constraint_violations", 0))},
                {"Metric": "Protective Trip", "Startup PI": str(bm.get("tripped", False)), "CASGS-RV": str(am.get("tripped", False))},
                {"Metric": "Safe Run Completed", "Startup PI": str(bm.get("safe", False)), "CASGS-RV": str(am.get("safe", False))}
            ]

            perf_df = pd.DataFrame(rows)
            show_table(perf_df)

            if bm.get("tripped") or am.get("tripped"):
                st.caption("⚠️ Note: Tripped trajectories terminate early upon protective trip. Their post-trip performance metrics are not directly comparable to completed runs.")
