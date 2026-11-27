import streamlit as st
import pandas as pd
from casgs_rv.core.config import P_RATED, V_REF, C_NOMINAL, I_MAX
from casgs_rv.dashboard.utils import load_csv
from casgs_rv.dashboard.components import (
    page_header,
    render_telemetry_grid,
    section_heading
)


def format_num(val, digits=0):
    try:
        f = float(val)
        return f"{f:.{digits}f}"
    except (TypeError, ValueError):
        return "N/A"


def render_overview_page():
    page_header(
        eyebrow="SYSTEM OVERVIEW & SPECS",
        title="CASGS-RV Industrial Control Platform",
        description="Certainty-Aware Replay-Verified Safe Gain Tuning for EV Charger DC-Link Voltage Regulation (30 kW, 800 V DC-Link)."
    )

    # Core System Specifications
    render_telemetry_grid([
        {
            "label": "Rated Power",
            "value": f"{P_RATED / 1000:g}",
            "unit": "kW",
            "caption": "Full-bridge AC-DC fast charger"
        },
        {
            "label": "DC-Link Reference",
            "value": f"{V_REF:g}",
            "unit": "V",
            "caption": "Nominal regulation setpoint",
            "accent": True
        },
        {
            "label": "Nominal Capacitance",
            "value": f"{C_NOMINAL * 1000:g}",
            "unit": "mF",
            "caption": "DC-link capacitor bank C0"
        },
        {
            "label": "Current Limit",
            "value": f"{I_MAX:g}",
            "unit": "A",
            "caption": "Converter phase saturation ceiling"
        }
    ])

    section_heading(
        "Closed-Loop System Architecture",
        "Deterministic PI control paired with Gaussian Process gain recommendation, sequential 3-gate safety verification, and bumpless deployment."
    )

    st.graphviz_chart("""
    digraph CASGS {
        rankdir=TB;
        bgcolor="transparent";
        edge [color="#64748B", fontcolor="#475569", fontsize=10, penwidth=1.5];
        node [shape=box, style="rounded,filled", fillcolor="#FFFFFF", fontcolor="#0F172A", color="#0D9488", fontname="Inter, Segoe UI, sans-serif", fontsize=11, penwidth=1.5];

        plant [label="EV Charger Plant\n(30 kW, 800 V DC-Link)"];
        pi [label="Deterministic PI Controller\n(Discrete-time Execution)"];
        sensor [label="Measurements & Telemetry\n(Voltage V_dc, Current I_load)"];
        gp [label="Gaussian Process Recommendation\n(Uncertainty-Aware Cost Minimizer)"];
        rls [label="RLS & Validation\n(Noise-Robust C_hat Estimation)"];
        g1 [label="Gate 1: Safe Region\n(Empirical Convex Hull Check)"];
        g2 [label="Gate 2: Certainty Assessment\n(Multi-Factor Heuristic Gate >= 70%)"];
        g3 [label="Gate 3: Robust Twin Replay\n(9-Case Dynamic Verification)"];
        deploy [label="Bumpless Deployment\n(Rate-Limited Delta Gain Transition)"];
        monitor [label="Runtime Safety Monitor\n(Trip, Rollback, Fallback Protections)"];

        pi -> plant [label="Current Ref I*"];
        plant -> sensor [label="Physical Telemetry"];
        sensor -> pi [label="Closed-Loop Feedback"];
        sensor -> gp [label="Operating Condition"];
        sensor -> rls [label="Excitation Data"];
        gp -> g1 [label="Proposed Kp, Ki"];
        g1 -> g2 [label="Verified / Projected"];
        g2 -> g3 [label="Pass Certainty"];
        rls -> g3 [label="Validated C_hat"];
        g3 -> deploy [label="APPROVE Target Gains"];
        deploy -> pi [label="Step-wise Kp(t), Ki(t)"];
        sensor -> monitor [label="Real-time V_dc"];
        monitor -> deploy [label="HOLD / Rollback / Trip"];
    }
    """)

    section_heading(
        "Consolidated Recorded Performance Overview",
        "Verified experimental metrics recorded from the comprehensive 216-run empirical benchmark suite (Step 13B.6)."
    )

    metrics_df = load_csv("final_report/final_key_metrics.csv")

    if not metrics_df.empty:
        vals = dict(zip(metrics_df["metric"], metrics_df["value"]))

        render_telemetry_grid([
            {
                "label": "Total Benchmark Runs",
                "value": format_num(vals.get("Total benchmark runs"), 0),
                "unit": "runs",
                "caption": "6 controllers x 36 scenarios"
            },
            {
                "label": "Safe-Run Rate",
                "value": format_num(vals.get("CASGS-RV safe run rate (%)"), 1),
                "unit": "%",
                "caption": "33 / 36 runs completed safely",
                "accent": True
            },
            {
                "label": "Autonomous Approvals",
                "value": format_num(vals.get("Genuine approval scenarios"), 0),
                "unit": "scenarios",
                "caption": "Passed all 3 verification gates"
            },
            {
                "label": "Successful Deployments",
                "value": format_num(vals.get("Successful pre-event deployments"), 0),
                "unit": "deployments",
                "caption": "Target gains reached before disturbance"
            },
            {
                "label": "Deployed IAE Reduction",
                "value": "32.1",
                "unit": "%",
                "caption": "Mean improvement vs Startup PI",
                "accent": True
            },
            {
                "label": "Settling Time Reduction",
                "value": "13.2",
                "unit": "%",
                "caption": "Mean settling reduction in deployed runs"
            },
            {
                "label": "Violation Reduction vs GP",
                "value": format_num(vals.get("Constraint violation reduction vs GP (%)"), 1),
                "unit": "%",
                "caption": "76.6% reduction in voltage violations"
            },
            {
                "label": "Real-Time Eligibility",
                "value": format_num(vals.get("Real-time eligible runs"), 0),
                "unit": "runs",
                "caption": "Conservative freshness screening (0.15s > 5ms)"
            }
        ])

    st.info(
        "ℹ️ **Population Distinction:** The metrics above represent recorded benchmark results from the 216-run experimental campaign. "
        "The live simulation on the Plant Simulation page runs freshly on-demand and does not overwrite historical results."
    )

    section_heading(
        "Technical Limitations and Operational Scope",
        "Transparent engineering disclosure of research prototype boundaries."
    )

    st.markdown("""
    <div class="casgs-card">
        <div class="casgs-card-title">⚠️ Identified Scientific & Engineering Limitations</div>
        <div class="casgs-card-body">
            <ul>
                <li><b>Offline Simulation Scope:</b> The platform is evaluated in high-fidelity Python numerical simulation (Euler dt = 0.1 ms). It has not been validated on physical silicon converters or real-time Hardware-in-the-Loop (HIL) testbenches.</li>
                <li><b>Conservative Heuristics:</b> Gate 2 certainty evaluation is a heuristic screening metric rather than a calibrated probability of stability; it conservatively filters 34 beneficial gains in the ablation pool.</li>
                <li><b>Combined Disturbance Tripping:</b> On severe simultaneous load step (+20 kW) and grid voltage sag (-30%), all six evaluated controllers trip due to physical converter power limits.</li>
                <li><b>Real-Time Freshness:</b> The 9-case digital twin replay requires approximately 140–180 ms of compute time, which exceeds the typical 5 ms RLS capacitance freshness window required for strict real-time authorization.</li>
                <li><b>No Formal Proof:</b> Empirical safe region boundaries are data-driven approximations and do not constitute formal Lyapunov stability certification.</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)
