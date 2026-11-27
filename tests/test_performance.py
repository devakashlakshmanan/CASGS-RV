
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    BENCHMARK_OUTPUT_DIR
)

from casgs_rv.evaluation.performance_evaluation import (
    METHODS,
    run_benchmark,
    summarize_results,
    calculate_paired_improvements
)


def main():

    output_dir = Path(
        BENCHMARK_OUTPUT_DIR
    )

    output_dir.mkdir(

        parents=True,

        exist_ok=True

    )

    print("=" * 65)

    print("CASGS-RV PERFORMANCE EVALUATION")

    print("=" * 65)

    results, waveforms, audit_logs = (
        run_benchmark()
    )

    summary = summarize_results(
        results
    )

    improvements = (
        calculate_paired_improvements(
            results
        )
    )

    results.to_csv(

        output_dir / "benchmark_results.csv",

        index=False

    )

    summary.to_csv(

        output_dir / "controller_summary.csv",

        index=False

    )

    improvements.to_csv(

        output_dir / "paired_improvements.csv",

        index=False

    )

    audit_logs.to_csv(

        output_dir / "benchmark_audit_log.csv",

        index=False

    )

    for category, group in results.groupby(
        "category"
    ):

        summarize_results(group).to_csv(

            output_dir
            / f"{category.lower()}_summary.csv",

            index=False

        )

    # ======================================
    # Graph 1: Performance comparison
    # ======================================

    ordered = summary.set_index(

        "method"

    ).reindex(METHODS)

    metrics = [

        (
            "mean_iae_completed",
            "Mean IAE (V.s)"
        ),

        (
            "mean_settling_ms",
            "Mean Settling Time (ms)"
        ),

        (
            "mean_overshoot_v",
            "Mean Overshoot (V)"
        ),

        (
            "total_constraint_violations",
            "Constraint Violations"
        ),

        (
            "safe_run_rate_pct",
            "Safe Run Rate (%)"
        ),

        (
            "trip_count",
            "Protective Trips"
        )

    ]

    fig, axes = plt.subplots(

        2, 3,

        figsize=(18, 10)

    )

    colors = [

        "#94a3b8",

        "#64748b",

        "#2563eb",

        "#d97706",

        "#0d9488"

    ]

    for ax, (column, title) in zip(

        axes.flat,

        metrics

    ):

        ax.bar(

            ordered.index,

            ordered[column],

            color=colors

        )

        ax.set_title(title)

        ax.tick_params(

            axis="x",

            rotation=30

        )

        ax.grid(

            axis="y",

            alpha=0.3

        )

    fig.suptitle(

        "CASGS-RV - Controller Comparison"

    )

    fig.tight_layout()

    fig.savefig(

        output_dir
        / "controller_comparison.png",

        dpi=180

    )

    # ======================================
    # Graph 2: Voltage waveform comparison
    # ======================================

    scenario_names = list(dict.fromkeys(

        row["scenario"]

        for row in waveforms

    ))

    rows = int(np.ceil(
        len(scenario_names) / 3
    ))

    fig2, axes2 = plt.subplots(

        rows,

        3,

        figsize=(18, 4 * rows)

    )

    for ax, name in zip(

        axes2.flat,

        scenario_names

    ):

        for row in waveforms:

            if row["scenario"] != name:

                continue

            ax.plot(

                row["time"] * 1000,

                row["voltage"],

                label=row["method"]

            )

        ax.axhline(

            V_REF,

            color="gray",

            linestyle=":"

        )

        for limit in [V_MIN, V_MAX]:

            ax.axhline(

                limit,

                color="red",

                linestyle=":"

            )

        ax.set_title(name)

        ax.set_xlabel("Time (ms)")

        ax.set_ylabel("DC-link Voltage (V)")

        ax.grid(True, alpha=0.3)

        ax.legend(fontsize=7)

    for ax in list(axes2.flat)[
        len(scenario_names):
    ]:

        ax.set_visible(False)

    fig2.tight_layout()

    fig2.savefig(

        output_dir
        / "voltage_comparison.png",

        dpi=180

    )

    # ======================================
    # Graph 3: Safety comparison heatmap
    # ======================================

    heatmap = results.pivot_table(

        index="scenario",

        columns="method",

        values="safe",

        aggfunc="mean"

    ).reindex(columns=METHODS)

    fig3, ax3 = plt.subplots(

        figsize=(12, 9)

    )

    image = ax3.imshow(

        heatmap.to_numpy(dtype=float),

        cmap="RdYlGn",

        vmin=0,

        vmax=1,

        aspect="auto"

    )

    ax3.set_xticks(

        range(len(heatmap.columns))

    )

    ax3.set_xticklabels(

        heatmap.columns,

        rotation=25,

        ha="right"

    )

    ax3.set_yticks(

        range(len(heatmap.index))

    )

    ax3.set_yticklabels(
        heatmap.index
    )

    for i in range(len(heatmap.index)):

        for j in range(len(heatmap.columns)):

            value = heatmap.iloc[i, j]

            if np.isfinite(value):

                ax3.text(

                    j,

                    i,

                    f"{value * 100:.0f}%",

                    ha="center",

                    va="center"

                )

    fig3.colorbar(

        image,

        ax=ax3,

        label="Safe Run Fraction"

    )

    ax3.set_title(

        "Scenario-wise Safety Performance"

    )

    fig3.tight_layout()

    fig3.savefig(

        output_dir
        / "safety_heatmap.png",

        dpi=180

    )

    # ======================================
    # Final benchmark summary
    # ======================================

    print("\n" + "=" * 65)

    print("CONTROLLER PERFORMANCE SUMMARY")

    print("=" * 65)

    print(summary.to_string(index=False))

    print("\nPAIRED PERFORMANCE IMPROVEMENTS")

    print(improvements.to_string(index=False))

    proposed = results.loc[

        results["method"].eq("CASGS-RV")

    ]

    print(

        "\nCASGS-RV historical approvals:",

        proposed["approval_available"].sum()

    )

    print(

        "Runs containing gain deployment:",

        (proposed["deployment_count"] > 0).sum()

    )

    print(

        "Total benchmark simulations:",

        len(results)

    )

    if not (
        proposed["deployment_count"] > 0
    ).any():

        print(

            "WARNING: No adaptive gain deployment "
            "was observed. Results do not establish "
            "the benefit of AI gain adaptation."

        )

    print(

        "\nPerformance evaluation completed."

    )

    plt.show()


if __name__ == "__main__":

    main()
