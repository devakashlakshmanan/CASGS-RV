
from pathlib import Path

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    ABLATION_OUTPUT_DIR,
    FINAL_REPORT_OUTPUT_DIR,
    FINAL_BENCHMARK_OUTPUT_DIR,
    E2E_OUTPUT_DIR,
    AI_APPROVAL_OUTPUT_DIR
)


def markdown_table(df):

    df = df.copy()

    def format_value(value):

        if pd.isna(value):

            return "N/A"

        if isinstance(value, (float, np.floating)):

            if not np.isfinite(value):

                return "N/A"

            return f"{value:.4g}"

        return str(value).replace("|", "/")

    header = (

        "| "

        + " | ".join(map(str, df.columns))

        + " |"

    )

    separator = (

        "| "

        + " | ".join(["---"] * len(df.columns))

        + " |"

    )

    rows = [

        "| "

        + " | ".join(

            format_value(value)

            for value in row

        )

        + " |"

        for row in df.itertuples(

            index=False,

            name=None

        )

    ]

    return "\n".join(

        [header, separator] + rows

    )


def read_required(path):

    path = Path(path)

    if not path.exists():

        raise FileNotFoundError(

            f"Required result missing: {path}"

        )

    return pd.read_csv(path)


def generate_final_report():

    benchmark_dir = Path(
        FINAL_BENCHMARK_OUTPUT_DIR
    )

    ablation_dir = Path(
        ABLATION_OUTPUT_DIR
    )

    e2e_dir = Path(
        E2E_OUTPUT_DIR
    )

    approval_dir = Path(
        AI_APPROVAL_OUTPUT_DIR
    )

    output_dir = Path(
        FINAL_REPORT_OUTPUT_DIR
    )

    output_dir.mkdir(

        parents=True,

        exist_ok=True

    )

    benchmark = read_required(

        benchmark_dir
        / "final_controller_summary.csv"

    )

    benchmark_results = read_required(

        benchmark_dir
        / "final_benchmark_results.csv"

    )

    paired = read_required(

        benchmark_dir
        / "final_paired_improvements.csv"

    )

    known = read_required(

        benchmark_dir
        / "known_summary.csv"

    )

    held_out = read_required(

        benchmark_dir
        / "held-out_summary.csv"

    )

    approvals = read_required(

        approval_dir
        / "autonomous_summary.csv"

    )

    e2e = read_required(

        e2e_dir / "e2e_summary.csv"

    ).iloc[0]

    e2e_improvements = read_required(

        e2e_dir
        / "e2e_paired_improvements.csv"

    )

    ablation = read_required(

        ablation_dir
        / "ablation_summary.csv"

    )

    contributions = read_required(

        ablation_dir
        / "gate_contributions.csv"

    )

    candidates = read_required(

        ablation_dir
        / "ablation_candidates.csv"

    )

    casgs = benchmark.loc[

        benchmark["method"] == "CASGS-RV"

    ].iloc[0]

    gp = benchmark.loc[

        benchmark["method"] == "Unfiltered GP"

    ].iloc[0]

    startup = benchmark.loc[

        benchmark["method"]
        == "Verified Startup PI"

    ].iloc[0]

    def reduction(old, new):

        if old <= 0:

            return np.nan

        return (old - new) / old * 100

    violation_reduction = reduction(

        gp["total_constraint_violations"],

        casgs["total_constraint_violations"]

    )

    deviation_reduction = reduction(

        gp["worst_voltage_deviation_v"],

        casgs["worst_voltage_deviation_v"]

    )

    approved = approvals.loc[

        approvals["decision"] == "APPROVE"

    ]

    paired_startup = paired.loc[

        (paired["baseline"] == "Verified Startup PI")

        &

        (paired["metric"] == "iae")

    ]

    paired_iae = (

        paired_startup.iloc[0][
            "mean_improvement_pct"
        ]

        if not paired_startup.empty

        else np.nan

    )

    key_metrics = pd.DataFrame([

        {

            "metric": "Total benchmark runs",

            "value": len(benchmark_results)

        },

        {

            "metric": "CASGS-RV safe run rate (%)",

            "value": casgs["safe_run_rate_pct"]

        },

        {

            "metric": "CASGS-RV protective trips",

            "value": casgs["trip_count"]

        },

        {

            "metric": "Constraint violation reduction vs GP (%)",

            "value": violation_reduction

        },

        {

            "metric": "Worst voltage deviation reduction vs GP (%)",

            "value": deviation_reduction

        },

        {

            "metric": "Paired IAE reduction vs Startup PI (%)",

            "value": paired_iae

        },

        {

            "metric": "Genuine approval scenarios",

            "value": len(approved)

        },

        {

            "metric": "Successful pre-event deployments",

            "value": e2e[
                "successful_pre_event_deployments"
            ]

        },

        {

            "metric": "Approved deployment tests passed",

            "value": e2e[
                "approved_deployment_tests_passed"
            ]

        },

        {

            "metric": "Real-time eligible runs",

            "value": e2e[
                "real_time_eligible_runs"
            ]

        },

        {

            "metric": "Ablation candidate tests",

            "value": len(candidates)

        }

    ])

    key_metrics.to_csv(

        output_dir / "final_key_metrics.csv",

        index=False

    )

    report = []

    def section(title, content):

        report.append(

            f"\n## {title}\n\n{content}\n"

        )

    report.append(

        "# CASGS-RV Final POC Performance Report\n"

        "\nCertainty-Aware Replay-Verified "

        "Safe Gain Tuning\n"

        "\nEV Charger DC-Link Control\n"

        "\nOffline Python Simulation\n"

    )

    section(

        "1. Executive Summary",

        "The proposed architecture combines "

        "Gaussian Process gain recommendation, "

        "empirical safe-region verification, "

        "certainty assessment, digital twin replay "

        "and controlled gain deployment.\n\n"

        + markdown_table(key_metrics)

    )

    section(

        "2. Comparative Controller Benchmark",

        markdown_table(

            benchmark[[

                "method",

                "safe_run_rate_pct",

                "trip_count",

                "total_constraint_violations",

                "mean_iae_completed",

                "mean_settling_ms",

                "worst_voltage_deviation_v"

            ]]

        )

        + "\n\nPerformance means are calculated "

        "from completed runs. Safety statistics "

        "include all runs."

    )

    section(

        "3. Known Operating Conditions",

        markdown_table(known)

    )

    section(

        "4. Held-Out Operating Conditions",

        markdown_table(held_out)

    )

    section(

        "5. Paired Performance Improvements",

        markdown_table(paired)

        + "\n\nPositive percentages indicate "

        "a reduction in the corresponding metric."

    )

    section(

        "6. Genuine Autonomous Approval",

        markdown_table(

            approvals[[

                "scenario",

                "decision",

                "stage",

                "reason"

            ]]

        )

    )

    section(

        "7. End-to-End Deployment",

        markdown_table(

            e2e.to_frame(

                name="Value"

            ).reset_index().rename(

                columns={"index": "Metric"}

            )

        )

        + "\n\n"

        + markdown_table(e2e_improvements)

    )

    section(

        "8. Individual Gate Ablation",

        markdown_table(ablation)

        + "\n\nThe ablation uses a common "

        "candidate pool and independent fixed-gain "

        "simulation validation. It does not represent "

        "actual autonomous gain deployment."

    )

    section(

        "9. Individual Gate Contributions",

        markdown_table(contributions)

        + "\n\nAdditional acceptances measure "

        "the marginal effect of removing one gate "

        "while retaining the other two. Gate effects "

        "may overlap."

    )

    section(

        "10. Technical Interpretation",

        f"CASGS-RV recorded "

        f"{casgs['total_constraint_violations']} "

        f"constraint violation events compared with "

        f"{gp['total_constraint_violations']} "

        f"for Unfiltered GP and "

        f"{startup['total_constraint_violations']} "

        f"for Verified Startup PI.\n\n"

        f"The mean paired IAE reduction relative "

        f"to Verified Startup PI was "

        f"{paired_iae:.2f}%.\n\n"

        "The comparison with Verified Startup PI "

        "provides a more direct assessment of the "

        "benefit of AI adaptation because both "

        "controllers use the same startup gains "

        "and supervisory protection.\n\n"

        "The comparative benchmark does not by "

        "itself isolate the contribution of each gate."

    )

    section(

        "11. Limitations",

        "- Simulation-only validation.\n"

        "- No hardware or HIL validation.\n"

        "- No formal stability guarantee.\n"

        "- Real-time replay freshness remains unresolved.\n"

        "- Approval and deployment use separate simulations.\n"

        "- Combined disturbance recovery remains a limitation.\n"

        "- Controller protection policies differ.\n"

        "- Early trips affect recorded violation counts.\n"

        "- Noise-free seed repetitions are deterministic.\n"

        "- Ablation uses known simulated capacitance.\n"

        "- Ablation bypasses upstream gate dependencies "

        "for diagnostic purposes only.\n"

        "- Ablation disables Gate 1 projection to "

        "preserve identical candidate gains.\n"

        "- Sensor diagnostics are partly assumed.\n"

        "- The independent validation criterion uses IAE "

        "rather than the full replay objective.\n"

        "- Gate ablation does not establish hardware safety."

    )

    section(

        "12. Conclusion",

        "The POC demonstrates the feasibility of "

        "AI-assisted PI gain recommendation, "

        "certainty-aware verification and controlled "

        "gain deployment in offline simulation.\n\n"

        "The results should be interpreted as "

        "empirical evidence of the proposed "

        "architecture, rather than proof of "

        "universal controller superiority or "

        "real-time deployment readiness."

    )

    report_path = (

        output_dir / "CASGS_RV_Final_Report.md"

    )

    report_path.write_text(

        "\n".join(report),

        encoding="utf-8"

    )

    print(

        f"\nFinal report generated: {report_path}"

    )


if __name__ == "__main__":

    generate_final_report()
