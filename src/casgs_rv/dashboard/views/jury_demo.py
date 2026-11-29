"""Page 8: Guided TECHgium Jury Demonstration Mode (Tasks 38–40)."""
from dataclasses import replace
import pandas as pd
import streamlit as st

from casgs_rv.core.config import C_NOMINAL, REFINED_SAFE_GAIN_PATH, STARTUP_KI, STARTUP_KP
from casgs_rv.plant.disturbances import DisturbanceScenario
from casgs_rv.simulation.protected_simulation import simulate_protected
from casgs_rv.evaluation.metrics import evaluate
from casgs_rv.dashboard.components import page_header, render_telemetry_grid, section_heading
from casgs_rv.dashboard.charts import benchmark_chart, render_chart, voltage_current_chart
from casgs_rv.dashboard.services.playback_adapter import build_playback_frames
from casgs_rv.dashboard.services.simulation_adapter import serialize_simulation_result
from casgs_rv.dashboard.services.state_manager import get_cached_pipeline, new_experiment_id
from casgs_rv.dashboard.utils import load_csv, run_dashboard_simulation
from casgs_rv.dashboard.scene3d.scene_component import render_3d_laboratory
from experiments.final_benchmark import get_final_scenarios

DEMOS = [
    {
        "id": "demo1",
        "title": "Demo 1 — Successful AI Optimization",
        "type": "live_scenario",
        "scenario": "Nominal Load Step",
        "seed": 2029,
        "testing": "Nominal 15 → 22.5 kW charging demand step.",
        "matters": "Proves CASGS-RV can safely improve transient voltage regulation when certainty and twin replay pass.",
        "happening": "RLS identifies capacitance, GP proposes faster gains, all 3 gates approve, and gains ramp bumplessly.",
        "demonstrates": "Offline simulation IAE drops significantly while staying safely within 760–840 V (offline approval, >5 ms RT window).",
    },
    {
        "id": "demo2",
        "title": "Demo 2 — Sudden Load Disturbance",
        "type": "live_scenario",
        "scenario": "Full Load Increase",
        "seed": 2029,
        "testing": "Large charging power surge from 3 kW to 30 kW.",
        "matters": "Tests how sudden EV fast-charger demand stresses the 800 V DC-link capacitor.",
        "happening": "Voltage sags at the step event while the deterministic PI controller and supervisory verification respond.",
        "demonstrates": "Physical voltage/current response and whether supervisory optimization is justified under heavy load.",
    },
    {
        "id": "demo3",
        "title": "Demo 3 — Uncertain Operating Condition (HOLD)",
        "type": "live_scenario",
        "scenario": "Sensor Noise",
        "seed": 2029,
        "testing": "High voltage sensor measurement noise.",
        "matters": "Noisy telemetry can mislead naive optimizers into deploying aggressive gains.",
        "happening": "Gate 2 sensor certainty drops below the 70% threshold and withholds AI deployment.",
        "demonstrates": "Choosing HOLD is an intentional protective action — existing proven startup gains remain active.",
    },
    {
        "id": "demo4",
        "title": "Demo 4 — Out-of-Domain Operating Condition",
        "type": "live_ood",
        "seed": 2029,
        "testing": "Unsupported 36 kW load demand outside GP training domain.",
        "matters": "ML models must never extrapolate blindly beyond their training envelope.",
        "happening": "GP domain check flags out-of-domain features and blocks candidate deployment.",
        "demonstrates": "Safe rejection of unsupported operating conditions while preserving deterministic control.",
    },
    {
        "id": "demo5",
        "title": "Demo 5 — Unsafe Candidate Blocked by Gate 3 (Recorded Ablation)",
        "type": "recorded_ablation",
        "testing": "Recorded counterfactual ablation candidate (`Combined Disturbances_2`).",
        "matters": "Shows why Gate 1 and Gate 2 alone are not always enough without dynamic replay.",
        "happening": "Candidate passed Gate 1 and Gate 2 (0.702 > 0.70) but failed Gate 3 (0/9 replay cases).",
        "demonstrates": "Recorded independent validation showed this blocked candidate would have caused 1 trip and 8 violations.",
    },
    {
        "id": "demo6",
        "title": "Demo 6 — AI / Sensor Failure Runtime Protection",
        "type": "live_fault",
        "fault_type": "sensor_nan",
        "seed": 2029,
        "testing": "Injected NaN sensor measurement fault at t = 0.40 s.",
        "matters": "Independent runtime protection must act immediately even if upstream telemetry fails.",
        "happening": "RuntimeSafetyMonitor detects invalid measurement, locks AI, and triggers protective shutdown.",
        "demonstrates": "Decoupled runtime protection prevents unverified or corrupted operation.",
    },
    {
        "id": "demo7",
        "title": "Demo 7 — 6-Controller Benchmark Comparison (Recorded 216 Runs)",
        "type": "recorded_benchmark",
        "testing": "Recorded 216-run benchmark across Manual, Startup, Gain-Scheduled, PSO, Unfiltered GP, and CASGS-RV.",
        "matters": "Quantifies safety vs performance trade-offs against conventional and unfiltered AI controllers.",
        "happening": "Compares completed-run IAE, constraint violations, and safe-run rates across 36 scenarios per controller.",
        "demonstrates": "76.58% fewer violations than Unfiltered GP and 9.62% paired IAE gain vs Startup PI (all 6 tripped on extreme combined stress).",
    },
]


def render_jury_demo_page():
    theme = st.session_state.get("ui_theme", "Light")
    page_header(
        eyebrow="GUIDED JURY DEMONSTRATION • TECHgium 10th EDITION",
        title="AI Proposes. Evidence Verifies. Control Executes.",
        description="Distraction-free presentation walkthrough of 7 verified live and recorded CASGS-RV demonstrations.",
    )

    idx = int(st.session_state.get("demo_index", 0))
    idx = max(0, min(len(DEMOS) - 1, idx))

    c_prev, c_sel, c_next, c_fs = st.columns([1, 3, 1, 1.3])
    if c_prev.button("◀ Previous", use_container_width=True, key="demo_prev"):
        idx = max(0, idx - 1)
    with c_sel:
        idx = st.selectbox(
            "Select Demo",
            list(range(len(DEMOS))),
            index=idx,
            format_func=lambda i: DEMOS[i]["title"],
            label_visibility="collapsed",
            key="demo_select",
        )
    if c_next.button("Next ▶", use_container_width=True, type="primary", key="demo_next"):
        idx = min(len(DEMOS) - 1, idx + 1)
    with c_fs:
        fs = st.checkbox("Presentation View", value=st.session_state.get("demo_fullscreen", False), key="demo_fs_chk")
        st.session_state.demo_fullscreen = fs

    st.session_state.demo_index = idx
    demo = DEMOS[idx]

    # Narration Banner (Task 40)
    st.markdown(f"""
    <div class="casgs-card" style="border-left:4px solid var(--casgs-primary);">
        <div class="casgs-card-title">🎯 {demo['title']} ({idx + 1} / {len(DEMOS)})</div>
        <div class="casgs-card-body">
            <b>What is being tested?</b> {demo['testing']}<br>
            <b>Why does it matter?</b> {demo['matters']}<br>
            <b>What is happening?</b> {demo['happening']}<br>
            <b>What does it demonstrate?</b> {demo['demonstrates']}
        </div>
    </div>
    """, unsafe_allow_html=True)

    if demo["type"].startswith("live_"):
        run_btn = st.button("▶ Execute Live Backend Demonstration", type="primary", key=f"btn_demo_run_{demo['id']}")
        cache_key = f"demo_cache_{demo['id']}"
        if run_btn:
            with st.spinner("Running live CASGS-RV backend..."):
                scenarios = {s.name: s for s, _ in get_final_scenarios()}
                pipeline = get_cached_pipeline()
                if demo["type"] == "live_scenario":
                    raw = run_dashboard_simulation(pipeline, scenarios[demo["scenario"]], test_seed=demo["seed"])
                elif demo["type"] == "live_ood":
                    ood_scen = DisturbanceScenario(
                        name="Out-of-Domain 36 kW", initial_load=15000.0, final_load=36000.0,
                        load_step_time=0.50, grid_sag_pu=0.90, grid_sag_start=0.55, grid_sag_duration=0.10,
                        noise_std=0.2, sensor_delay=0.0, capacitance=C_NOMINAL, duration=0.80, seed=2032,
                    )
                    raw = run_dashboard_simulation(pipeline, ood_scen, test_seed=demo["seed"])
                else:
                    scen = replace(scenarios["Nominal Load Step"], duration=0.80, load_step_time=0.50, grid_sag_start=0.55, seed=demo["seed"])
                    b = simulate_protected(scen, gate3_result=None, initial_kp=STARTUP_KP, initial_ki=STARTUP_KI, safe_gain_path=REFINED_SAFE_GAIN_PATH)
                    f = simulate_protected(scen, gate3_result=None, initial_kp=STARTUP_KP, initial_ki=STARTUP_KI, safe_gain_path=REFINED_SAFE_GAIN_PATH, fault_type=demo["fault_type"], fault_time=0.40)
                    raw = {
                        "scenario": scen,
                        "approval": {"decision": "HOLD", "stage": "RUNTIME_FAULT", "reason": f"Injected {demo['fault_type']}"},
                        "baseline": b, "adaptive": f, "baseline_metrics": evaluate(b), "adaptive_metrics": evaluate(f),
                        "candidate_audit": pd.DataFrame(), "replay_cases": pd.DataFrame(),
                        "deployment_log": pd.DataFrame(f.get("deployment_log", [])), "runtime_log": pd.DataFrame(f.get("runtime_log", [])),
                        "gain_updates": 0, "target_reached": False, "iae_improvement_pct": None, "real_time_eligible": False, "conservative_age_s": 0.0,
                    }
                adapted = serialize_simulation_result(raw, experiment_id=new_experiment_id())
                st.session_state[cache_key] = {"raw": raw, "adapted": adapted}

        res = st.session_state.get(cache_key)
        if res is None:
            st.info("👆 Click **Execute Live Backend Demonstration** above to run this scenario live.")
            return

        adapted = res["adapted"]
        raw = res["raw"]
        app = adapted["approval"]
        expl = adapted["explanation"]

        render_telemetry_grid([
            {"type": "status", "label": "AI Decision", "value": app["decision"], "caption": f"Stage: {app.get('stage')}", "accent": app["decision"] == "APPROVE"},
            {"label": "Gain Updates", "value": str(adapted["gain_updates"]), "unit": "steps", "caption": "Bumpless transitions"},
            {"label": "IAE Improvement", "value": f"{adapted['iae_improvement_pct']:.2f}%" if adapted.get("iae_improvement_pct") is not None else "N/A", "caption": "vs Startup PI", "accent": True},
            {"type": "status", "label": "Safety State", "value": adapted["adaptive"]["final_safety_state"], "caption": f"Tripped: {adapted['adaptive_metrics']['tripped']}"},
        ])
        st.info(f"**Why?** {expl['plain_summary']} {expl['protection_note']}")

        render_3d_laboratory(
            {
                "scenario": adapted["scenario"],
                "approval": app,
                "specs": adapted["specs"],
                "gain_updates": adapted["gain_updates"],
                "playback": build_playback_frames(adapted, max_frames=220),
            },
            mode="plant",
            theme=theme,
            height=540 if fs else 460,
        )
        if not fs:
            render_chart(voltage_current_chart(raw["baseline"], raw["adaptive"], raw["scenario"]), height=380, key=f"demo_vc_{demo['id']}")

    elif demo["type"] == "recorded_ablation":
        abl_cand = load_csv("ablation/ablation_candidates.csv")
        if not abl_cand.empty:
            crit = abl_cand[
                (abl_cand["gate1_passed"] == True)
                & (abl_cand["gate2_passed"] == True)
                & (abl_cand["gate3_passed"] == False)
                & (abl_cand["independent_safe"] == False)
            ]
            if not crit.empty:
                c = crit.iloc[0]
                render_telemetry_grid([
                    {"type": "status", "label": "Gate 1 (Safe Region)", "value": "PASS", "caption": "Empirical boundary satisfied"},
                    {"type": "status", "label": "Gate 2 (Certainty)", "value": "PASS", "caption": f"Score: {c['overall_certainty']:.3f} > 0.70"},
                    {"type": "status", "label": "Gate 3 (Twin Replay)", "value": "REJECT", "caption": f"{int(c['replay_passed_cases'])}/{int(c['replay_total_cases'])} cases passed"},
                    {"type": "status", "label": "Independent Check", "value": "FAIL", "caption": f"{int(c['independent_trips'])} trip, {int(c['independent_violations'])} violations"},
                ])
                st.dataframe(crit[["candidate_id", "scenario", "kp", "ki", "overall_certainty", "gate1_passed", "gate2_passed", "gate3_passed", "independent_trips", "independent_violations"]], use_container_width=True, hide_index=True)

    elif demo["type"] == "recorded_benchmark":
        summary_df = load_csv("final_benchmark/final_controller_summary.csv")
        if not summary_df.empty:
            render_telemetry_grid([
                {"label": "Benchmark Runs", "value": "216", "unit": "runs", "caption": "6 controllers × 36 scenarios"},
                {"label": "Safe-Run Rate", "value": "91.7", "unit": "%", "caption": "33/36 (all 6 tripped on extreme stress)", "accent": True},
                {"label": "Violation Reduction", "value": "76.6", "unit": "%", "caption": "vs Unfiltered GP (26 vs 111)"},
                {"label": "Paired IAE Gain", "value": "9.62", "unit": "%", "caption": "vs Startup PI (32.1% when deployed)"},
            ])
            render_chart(benchmark_chart(summary_df, "total_constraint_violations", "Total Constraint Violations (Lower is Safer)"), height=340, key="demo_bench_viol")
            render_chart(benchmark_chart(summary_df, "mean_iae_completed", "Mean Completed-Run IAE (V·s)"), height=340, key="demo_bench_iae")
