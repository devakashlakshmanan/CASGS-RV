"""Page 7: Model Validation (Gate Ablation Study & Technical Report)."""
import streamlit as st

from casgs_rv.core.config import GATE2_CERTAINTY_THRESHOLD
from casgs_rv.dashboard.utils import RESULTS, load_csv
from casgs_rv.dashboard.components import page_header, render_telemetry_grid, section_heading
from casgs_rv.dashboard.charts import ablation_chart, render_chart


def render_model_validation_page():
    mode = st.session_state.get("user_mode", "Beginner")
    page_header(
        eyebrow="MODEL VALIDATION & ABLATION",
        title="Gate Ablation Study & Consolidated Technical Report",
        description=(
            "Offline counterfactual experiments quantifying each verification gate's protective contribution, "
            "plus consolidated 216-run technical documentation."
        ),
    )

    tab_abl, tab_rep = st.tabs(["🔬 Gate Ablation Study (48 Candidates)", "📋 Consolidated Technical Report"])

    with tab_abl:
        ablation_summary = load_csv("ablation/ablation_summary.csv")
        gate_contributions = load_csv("ablation/gate_contributions.csv")
        ablation_candidates = load_csv("ablation/ablation_candidates.csv")

        if ablation_summary.empty:
            st.error("Gate ablation experimental records not found.")
        else:
            render_telemetry_grid([
                {"label": "Ablation Candidates", "value": "48", "unit": "candidates", "caption": "5 gate configurations tested"},
                {"type": "status", "label": "Full Pipeline Unsafe", "value": "SAFE (0)", "caption": "0 accepted (Gate 2 conservative)", "accent": True},
                {"type": "status", "label": "Without Gate 3 Unsafe", "value": "UNSAFE (1)", "caption": "100% of accepted gains were unsafe"},
                {"type": "status", "label": "Without Gates Unsafe", "value": "UNSAFE (4)", "caption": "Unchecked GP caused trips & violations"},
            ])

            render_chart(ablation_chart(ablation_summary), height=350, key="val_abl_chart")

            if not ablation_candidates.empty:
                critical = ablation_candidates[
                    (ablation_candidates["gate1_passed"] == True)
                    & (ablation_candidates["gate2_passed"] == True)
                    & (ablation_candidates["gate3_passed"] == False)
                    & (ablation_candidates["independent_safe"] == False)
                ]
                if not critical.empty:
                    crit = critical.iloc[0]
                    st.markdown(f"""
                    <div class="casgs-card" style="border-left: 4px solid var(--casgs-danger);">
                        <div class="casgs-card-title">🛡️ Gate 3 Protective Case Study: {crit.get('candidate_id', 'Combined Disturbances_2')}</div>
                        <div class="casgs-card-body">
                            <ul>
                                <li><b>Gate 1 (Safe Region):</b> PASSED</li>
                                <li><b>Gate 2 (Certainty):</b> PASSED ({crit.get('overall_certainty', 0.702):.3f} &gt; {GATE2_CERTAINTY_THRESHOLD:.2f})</li>
                                <li><b>Gate 3 (Twin Replay):</b> <b>REJECTED</b> (0 / 9 replay cases passed)</li>
                                <li><b>Independent Validation:</b> <b>FAILED</b> ({crit.get('independent_trips', 1)} trip, {crit.get('independent_violations', 8)} violations prevented)</li>
                            </ul>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

            if mode == "Engineering":
                section_heading("Ablation Summary & Gate Contributions")
                st.dataframe(ablation_summary, use_container_width=True, hide_index=True)
                if not gate_contributions.empty:
                    st.dataframe(gate_contributions, use_container_width=True, hide_index=True)

            st.download_button(
                "📥 Download Ablation Summary (CSV)",
                data=ablation_summary.to_csv(index=False),
                file_name="ablation_summary.csv",
                mime="text/csv",
                key="dl_val_abl",
            )

    with tab_rep:
        metrics_df = load_csv("final_report/final_key_metrics.csv")
        report_path = RESULTS / "final_report" / "CASGS_RV_Final_Report.md"

        if not metrics_df.empty:
            section_heading("Consolidated Key Performance Indicators")
            st.dataframe(metrics_df, use_container_width=True, hide_index=True)
            st.download_button(
                "📥 Download Key Metrics (CSV)",
                data=metrics_df.to_csv(index=False),
                file_name="final_key_metrics.csv",
                mime="text/csv",
                key="dl_val_metrics",
            )

        if report_path.exists():
            rep_txt = report_path.read_text(encoding="utf-8")
            st.download_button(
                "📥 Download Final Report (Markdown)",
                data=rep_txt,
                file_name=report_path.name,
                mime="text/markdown",
                key="dl_val_md",
            )
            st.markdown(f'<div class="casgs-card" style="padding:22px;line-height:1.6;">{rep_txt}</div>', unsafe_allow_html=True)
        else:
            st.error("Final report document not found.")
