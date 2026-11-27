import streamlit as st
from pathlib import Path
from casgs_rv.dashboard.utils import RESULTS, load_csv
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
            key=f"dl_rep_{filename.replace('.', '_')}"
        )


def render_report_page():
    page_header(
        eyebrow="DOCUMENTATION & AUDIT",
        title="Final Proof-of-Concept Technical Report",
        description="Consolidated experimental validation report, key performance indicators, safety claims, and scientific limitations."
    )

    report_path = RESULTS / "final_report" / "CASGS_RV_Final_Report.md"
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
                "label": "Safe Run Rate",
                "value": format_num(vals.get("CASGS-RV safe run rate (%)"), 1),
                "unit": "%",
                "caption": "33 / 36 runs completed safely",
                "accent": True
            },
            {
                "label": "Deployed IAE Reduction",
                "value": "32.1",
                "unit": "%",
                "caption": "Mean improvement in deployed runs"
            },
            {
                "label": "Violation Reduction",
                "value": format_num(vals.get("Constraint violation reduction vs GP (%)"), 1),
                "unit": "%",
                "caption": "Reduction relative to Unfiltered GP"
            }
        ])

    section_heading("Consolidated Key Performance Indicators")
    show_table(metrics_df)
    show_download(metrics_df, "final_key_metrics.csv")

    if report_path.exists():
        report_content = report_path.read_text(encoding="utf-8")

        c1, c2 = st.columns([2, 1])
        with c1:
            section_heading("Executive Engineering Report", "Official Markdown report document.")
        with c2:
            st.download_button(
                "📥 Download Markdown Report",
                data=report_content,
                file_name=report_path.name,
                mime="text/markdown",
                key="btn_dl_final_md_report"
            )

        st.markdown(f"""
        <div class="casgs-card" style="padding: 24px; max-width: 1200px; line-height: 1.65;">
            {report_content}
        </div>
        """, unsafe_allow_html=True)
    else:
        st.error(f"Final report document could not be found at {report_path}.")
