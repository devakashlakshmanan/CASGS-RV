
from pathlib import Path

import pandas as pd

import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    FINAL_BENCHMARK_OUTPUT_DIR,
    FINAL_BENCHMARK_SEEDS
)

from experiments.final_benchmark import (
    METHODS,
    run_benchmark,
    summarize_benchmark,
    calculate_paired_improvements
)


OUTPUT_DIR = Path(
    FINAL_BENCHMARK_OUTPUT_DIR
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


def plot_summary(summary):

    summary = summary.set_index(
        "method"
    ).reindex(METHODS)

    charts = [

        (

            "mean_iae_completed",

            "Mean IAE (completed runs)",

            "iae_comparison.png"

        ),

        (

            "mean_settling_ms",

            "Mean settling time (ms)",

            "settling_time_comparison.png"

        ),

        (

            "safe_run_rate_pct",

            "Safe run rate (%)",

            "safety_comparison.png"

        ),

        (

            "total_constraint_violations",

            "Constraint violation events",

            "constraint_comparison.png"

        ),

        (

            "trip_count",

            "Protective trips",

            "trip_comparison.png"

        )

    ]

    colors = [

        "teal" if method == "CASGS-RV"

        else "steelblue"

        for method in METHODS

    ]

    for column, title, filename in charts:

        fig, ax = plt.subplots(

            figsize=(10, 5)

        )

        summary[column].plot.bar(

            ax=ax,

            color=colors

        )

        ax.set_title(title)

        ax.set_ylabel(title)

        ax.set_xlabel("")

        ax.tick_params(

            axis="x",

            rotation=25

        )

        ax.grid(

            axis="y",

            alpha=0.25

        )

        fig.tight_layout()

        fig.savefig(

            OUTPUT_DIR / filename,

            dpi=150

        )

        plt.close(fig)


def plot_waveforms(
    scenario,
    waveforms
):

    fig, ax = plt.subplots(

        figsize=(11, 6)

    )

    for method, result in waveforms.items():

        ax.plot(

            result["time"],

            result["voltage"],

            label=method,

            linewidth=(

                2.2 if method == "CASGS-RV"

                else 1.2

            )

        )

    ax.axhline(

        V_REF,

        color="black",

        linestyle=":"

    )

    for limit in [V_MIN, V_MAX]:

        ax.axhline(

            limit,

            color="red",

            linestyle="--",

            alpha=0.5

        )

    ax.set_title(

        f"Controller Comparison: {scenario}"

    )

    ax.set_xlabel("Time (s)")

    ax.set_ylabel("DC-link voltage (V)")

    ax.legend()

    ax.grid(alpha=0.25)

    filename = "".join(

        c.lower() if c.isalnum() else "_"

        for c in scenario

    )

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR

        / f"{filename}_comparison.png",

        dpi=150

    )

    plt.close(fig)


def main():

    print("=" * 70)

    print("CASGS-RV FINAL COMPARATIVE BENCHMARK")

    print("=" * 70)

    records = []

    approvals = {}

    audit = []

    waveforms = {}

    for record, result, approval in run_benchmark():

        records.append(record)

        scenario = record["scenario"]

        method = record["method"]

        seed = record["seed"]

        approvals[scenario] = approval

        for item in result.get(

            "deployment_history",

            []

        ):

            audit.append({

                "scenario": scenario,

                "seed": seed,

                "method": method,

                "log_type": "DEPLOYMENT",

                **item

            })

        for item in result.get(

            "runtime_history",

            []

        ):

            audit.append({

                "scenario": scenario,

                "seed": seed,

                "method": method,

                "log_type": "RUNTIME",

                **item

            })

        # Retain only one scenario's
        # waveforms at a time.

        if seed == FINAL_BENCHMARK_SEEDS[0]:

            waveforms[method] = {

                "time": result["time"],

                "voltage": result["voltage"]

            }

            if len(waveforms) == len(METHODS):

                plot_waveforms(

                    scenario,

                    waveforms

                )

                waveforms.clear()

        # Save progress after each run.

        pd.DataFrame(records).to_csv(

            OUTPUT_DIR

            / "final_benchmark_results.csv",

            index=False

        )

        pd.DataFrame(

            list(approvals.values())

        ).to_csv(

            OUTPUT_DIR

            / "final_approval_summary.csv",

            index=False

        )

    df = pd.DataFrame(records)

    summary = summarize_benchmark(df)

    summary.to_csv(

        OUTPUT_DIR

        / "final_controller_summary.csv",

        index=False

    )

    for category in ["Known", "Held-out"]:

        subset = df.loc[

            df["category"] == category

        ]

        summarize_benchmark(subset).to_csv(

            OUTPUT_DIR

            / f"{category.lower()}_summary.csv",

            index=False

        )

    paired = calculate_paired_improvements(df)

    paired.to_csv(

        OUTPUT_DIR

        / "final_paired_improvements.csv",

        index=False

    )

    pd.DataFrame(audit).to_csv(

        OUTPUT_DIR

        / "final_benchmark_audit.csv",

        index=False

    )

    plot_summary(summary)

    print("\n" + "=" * 70)

    print("FINAL BENCHMARK REPORT")

    print("=" * 70)

    print("Total runs:", len(df))

    print(

        "Expected runs:",

        12 * len(FINAL_BENCHMARK_SEEDS)

        * len(METHODS)

    )

    print(

        summary[[

            "method",

            "safe_runs",

            "safe_run_rate_pct",

            "trip_count",

            "total_constraint_violations",

            "mean_iae_completed",

            "mean_settling_ms",

            "total_gain_updates"

        ]].to_string(index=False)

    )

    print(

        "\nFinal comparative benchmark completed."

    )


if __name__ == "__main__":

    main()
