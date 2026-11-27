import streamlit as st
import pandas as pd

from casgs_rv.dashboard.utils import load_csv
from casgs_rv.dashboard.components import (
    page_header,
    render_telemetry_grid,
    section_heading
)
from casgs_rv.dashboard.charts import render_chart, benchmark_chart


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
            key=f"dl_bench_{filename.replace('.', '_')}"
        )


def render_benchmark_page():
    page_header(
        eyebrow="PERFORMANCE ANALYTICS",
        title="Comparative Controller Benchmark",
        description="Comprehensive 216-run empirical benchmark comparing CASGS-RV against 5 baseline and heuristic controllers across known and held-out operating conditions."
    )

    category = st.selectbox(
        "Select Operating Condition Subset",
        [
            "All Conditions (36 runs each)",
            "Known Conditions (24 runs each)",
            "Held-out Conditions (12 runs each)"
        ],
        key="benchmark_conditions_select"
    )

    file_mapping = {
        "All Conditions (36 runs each)": "final_benchmark/final_controller_summary.csv",
        "Known Conditions (24 runs each)": "final_benchmark/known_summary.csv",
        "Held-out Conditions (12 runs each)": "final_benchmark/held-out_summary.csv"
    }

    summary_df = load_csv(file_mapping[category])

    if summary_df.empty:
        st.error("Benchmark summary dataset could not be located.")
        return

    casgs_row = summary_df.loc[summary_df["method"] == "CASGS-RV"]
    if not casgs_row.empty:
        crow = casgs_row.iloc[0]
        render_telemetry_grid([
            {
                "label": "CASGS-RV Safe Run Rate",
                "value": f"{crow['safe_run_rate_pct']:.1f}",
                "unit": "%",
                "caption": f"{int(crow['safe_runs'])} / {int(crow['total_runs'])} runs completed safely",
                "accent": True
            },
            {
                "label": "Mean Completed IAE",
                "value": f"{crow['mean_iae_completed']:.4f}",
                "unit": "V·s",
                "caption": "Average error across completed runs"
            },
            {
                "label": "Mean Settling Time",
                "value": f"{crow['mean_settling_ms']:.2f}",
                "unit": "ms",
                "caption": "Average regulation recovery time"
            },
            {
                "label": "Constraint Violations",
                "value": str(int(crow["total_constraint_violations"])),
                "unit": "events",
                "caption": "Soft voltage boundary breaches"
            },
            {
                "label": "Protective Trips",
                "value": str(int(crow["trip_count"])),
                "unit": "trips",
                "caption": "Severe combined disturbance runs"
            }
        ])

    metric_options = {
        "Mean Completed-run IAE (V·s)": "mean_iae_completed",
        "Mean Settling Time (ms)": "mean_settling_ms",
        "Total Constraint Violations": "total_constraint_violations",
        "Safe Run Rate (%)": "safe_run_rate_pct",
        "Protective Trips": "trip_count",
        "Worst Voltage Deviation (V)": "worst_voltage_deviation_v",
        "Mean Overshoot (V)": "mean_overshoot_v",
        "Mean Undershoot (V)": "mean_undershoot_v"
    }

    c1, c2 = st.columns([1, 2])
    with c1:
        selected_metric_label = st.selectbox(
            "Select Comparison Metric",
            list(metric_options.keys()),
            key="benchmark_metric_select"
        )

    metric_col = metric_options[selected_metric_label]
    fig_bench = benchmark_chart(summary_df, metric_col, selected_metric_label)
    render_chart(fig_bench, height=330)

    section_heading("Benchmark Summary Table")
    show_table(summary_df)
    show_download(summary_df, f"benchmark_{category.split()[0].lower()}_summary.csv")

    st.markdown("""
    <div class="casgs-card">
        <div class="casgs-card-title">⚠️ Benchmark Methodology Disclosures</div>
        <div class="casgs-card-body">
            <ul>
                <li><b>Protection Differences:</b> Protection policies differ across controller architectures. Early protective trips stop voltage monitoring early, which artificially lowers recorded violation counts.</li>
                <li><b>Completed-run Means:</b> Mean IAE and Settling Time are calculated over completed runs only to avoid averaging undefined post-trip waveforms.</li>
                <li><b>Identical Safe-Run Rates:</b> All six controllers achieved an identical 91.7% safe run rate (33/36) because all controllers tripped on the extreme combined disturbance scenario.</li>
                <li><b>Safety-First Design:</b> CASGS-RV focuses on certainty-aware verification and safety bounding rather than unconstrained pursuit of minimal IAE.</li>
            </ul>
        </div>
    </div>
    """, unsafe_allow_html=True)

    section_heading(
        "Paired Improvement Analysis",
        "Direct matched-scenario improvement analysis comparing CASGS-RV against baseline controllers."
    )

    paired_df = load_csv("final_benchmark/final_paired_improvements.csv")

    if not paired_df.empty:
        baseline_options = paired_df["baseline"].unique().tolist()
        chosen_baseline = st.selectbox(
            "Select Comparison Baseline",
            baseline_options,
            key="paired_baseline_select"
        )

        matched_paired = paired_df.loc[paired_df["baseline"] == chosen_baseline]
        show_table(matched_paired)
        show_download(matched_paired, f"paired_improvements_{chosen_baseline.replace(' ', '_').lower()}.csv")
