"""Page 1: Home & Getting Started (Task 6 — Beginner Onboarding & System Overview)."""
import streamlit as st
from casgs_rv.core.config import (
    C_NOMINAL,
    GATE2_CERTAINTY_THRESHOLD,
    I_MAX,
    P_RATED,
    V_MAX,
    V_MIN,
    V_REF,
    V_TRIP_MAX,
    V_TRIP_MIN,
)
from casgs_rv.dashboard.components import (
    page_header,
    render_telemetry_grid,
    section_heading,
)


def render_home_page():
    mode = st.session_state.get("user_mode", "Beginner")
    page_header(
        eyebrow="HOME & GETTING STARTED • TECHgium 10th EDITION",
        title="CASGS-RV: 3D EV Charging & AI Control Laboratory",
        description=(
            "Certainty-Aware Replay-Verified Safe Gain Tuning for EV Fast-Charger DC-Link Voltage Regulation. "
            "Core principle: AI proposes. Evidence verifies. Control executes."
        ),
    )

    render_telemetry_grid([
        {"label": "Rated Charger Power", "value": f"{P_RATED/1000:g}", "unit": "kW", "caption": "30 kW EV fast charger"},
        {"label": "Target DC-Link Voltage", "value": f"{V_REF:g}", "unit": "V", "caption": "Must stay near 800 V", "accent": True},
        {"label": "Nominal Capacitance", "value": f"{C_NOMINAL*1000:g}", "unit": "mF", "caption": "Energy buffer (±30% aging)"},
        {"label": "Current Limit", "value": f"±{I_MAX:g}", "unit": "A", "caption": "Hardware protection ceiling"},
    ])

    section_heading(
        "Interactive Beginner Guide: How EV Charger Control Works",
        "Understand the system in 60 seconds — no prior AI or power electronics background needed.",
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("""
        <div class="casgs-card">
            <div class="casgs-card-title">🔋 1. What is the DC-Link & Why Keep Voltage Stable?</div>
            <div class="casgs-card-body">
                Inside a 30 kW EV fast charger, the <b>DC-link capacitor</b> acts like a short-term energy buffer at <b>800 V</b> between the AC grid converter and the electric vehicle.<br><br>
                When the car suddenly asks for more power (or the grid voltage dips), the 800 V level can sag or spike. Staying inside <b>760–840 V</b> keeps charging smooth; crossing <b>720–880 V</b> triggers an emergency shutdown (trip).
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="casgs-card">
            <div class="casgs-card-title">🎛️ 2. What Does the PI Controller Do?</div>
            <div class="casgs-card-body">
                A <b>PI (Proportional-Integral) controller</b> adjusts converter current every <b>0.1 ms</b> to hold voltage at 800 V using two tuning numbers: <b>Kp</b> (instant reaction) and <b>Ki</b> (steady correction).<br><br>
                Fixed gains tuned for one condition can become sluggish or oscillatory when capacitor health or charging load changes.
            </div>
        </div>
        """, unsafe_allow_html=True)

    with c2:
        st.markdown("""
        <div class="casgs-card">
            <div class="casgs-card-title">🧠 3. Why Does AI Need 3 Verification Gates?</div>
            <div class="casgs-card-body">
                Our Gaussian Process (GP) AI can recommend faster gains, but <b>blindly deploying AI gains is risky</b>.<br><br>
                CASGS-RV never lets AI drive power switches directly. Instead, AI proposals must pass <b>Gate 1</b> (safe gain region), <b>Gate 2</b> (certainty ≥ 70%), and <b>Gate 3</b> (9-case Digital Twin replay) before a smooth <b>bumpless</b> update is allowed.
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="casgs-card">
            <div class="casgs-card-title">🚀 4. How to Explore This Laboratory</div>
            <div class="casgs-card-body">
                <ul>
                    <li><b>⚡ 3D Control Laboratory:</b> Change charging demand, preview disturbances, run a simulation, and watch live 3D power & control flows.</li>
                    <li><b>🔄 Step-by-Step Workflow:</b> Walk through all 12 CASGS-RV stages in 3D.</li>
                    <li><b>🧠 AI Decision Centre:</b> See plain-language reasons for APPROVE or HOLD and explore the 3D Safe Gain Region.</li>
                    <li><b>🎯 Guided Jury Demo:</b> Launch the 7-part presentation mode.</li>
                </ul>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with st.expander("📖 Plain-Language Glossary (Kp, Ki, IAE, GP Uncertainty, Digital Twin, RLS, HOLD, Rollback, Bumpless)"):
        st.markdown("""
        | Term | Plain-Language Meaning |
        |---|---|
        | **Kp & Ki** | Tuning knobs of the PI controller: `Kp` reacts immediately to voltage error; `Ki` eliminates lingering steady-state error. |
        | **IAE** | *Integral Absolute Error* — total voltage deviation accumulated over time. Lower IAE means tighter voltage regulation. |
        | **RLS** | *Recursive Least Squares* — online estimator that measures capacitor health (`C_hat`) from voltage/current changes. |
        | **GP Uncertainty** | How unsure the AI model is about a gain recommendation in unfamiliar operating conditions. |
        | **Digital Twin** | A virtual replica of the charger calibrated with `C_hat` used to test candidate gains across 9 stress scenarios before deployment. |
        | **HOLD** | A protective pause: the AI was not confident enough or failed a check, so the charger safely keeps its proven startup gains. |
        | **Bumpless Transfer** | Updating `Kp` and `Ki` without causing a sudden current spike or step jump. |
        | **Rollback / Trip** | If runtime monitoring detects oscillation or a `720–880 V` breach, it reverts gains (`Rollback`) or shuts down safely (`Trip`). |
        """)

    if mode == "Engineering":
        section_heading("Active Control Envelope (Live Configuration)")
        render_telemetry_grid([
            {"label": "Soft Band", "value": f"{V_MIN:g}–{V_MAX:g}", "unit": "V", "caption": "Regulation envelope"},
            {"label": "Hard Trip Band", "value": f"{V_TRIP_MIN:g}–{V_TRIP_MAX:g}", "unit": "V", "caption": "Protective shutdown"},
            {"label": "Gate 2 Floor", "value": f"{GATE2_CERTAINTY_THRESHOLD:.2f}", "unit": "", "caption": "Minimum certainty"},
        ])

    st.info(
        "ℹ️ **Scope Disclosure:** CASGS-RV is an offline Python Software-in-the-Loop (SIL) proof of concept. "
        "Offline approvals and recorded benchmark playbacks are explicitly distinguished from real-time hardware control."
    )
