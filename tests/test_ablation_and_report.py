
from pathlib import Path

import pandas as pd

import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    ABLATION_OUTPUT_DIR
)

from experiments.gate_ablation import (
    GateAblationStudy,
    summarize_ablation,
    calculate_gate_contributions
)

from experiments.final_performance_report import (
    generate_final_report
)


OUTPUT_DIR = Path(
    ABLATION_OUTPUT_DIR
)

OUTPUT_DIR.mkdir(

    parents=True,

    exist_ok=True

)


def plot_ablation(summary):

    data = summary.set_index(
        "configuration"
    )

    charts = [

        (

            "acceptance_rate_pct",

            "Candidate Acceptance Rate (%)",

            "ablation_acceptance.png"

        ),

        (

            "unsafe_acceptances",

            "Unsafe Candidate Acceptances",

            "ablation_unsafe_acceptance.png"

        ),

        (

            "beneficial_rejections",

            "Beneficial Candidate Rejections",

            "ablation_beneficial_rejection.png"

        ),

        (

            "accepted_candidate_violations",

            "Accepted Candidate Constraint Violations",

            "ablation_violations.png"

        )

    ]

    for column, title, filename in charts:

        fig, ax = plt.subplots(

            figsize=(10, 5)

        )

        colors = [

            "teal"

            if name == "Full CASGS-RV"

            else "steelblue"

            for name in data.index

        ]

        data[column].plot.bar(

            ax=ax,

            color=colors

        )

        ax.set_title(title)

        ax.set_ylabel(title)

        ax.set_xlabel("")

        ax.tick_params(

            axis="x",

            rotation=20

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


def plot_gate_contributions(contributions):

    data = contributions.set_index(
        "removed_gate"
    )

    fig, ax = plt.subplots(

        figsize=(9, 5)

    )

    data[[

        "additional_unsafe_acceptances",

        "additional_beneficial_acceptances"

    ]].plot.bar(

        ax=ax,

        color=["indianred", "teal"]

    )

    ax.set_title(

        "Marginal Contribution of Each Gate"

    )

    ax.set_ylabel(

        "Additional accepted candidates"

    )

    ax.set_xlabel("Removed verification gate")

    ax.tick_params(

        axis="x",

        rotation=0

    )

    ax.grid(

        axis="y",

        alpha=0.25

    )

    fig.tight_layout()

    fig.savefig(

        OUTPUT_DIR
        / "individual_gate_contributions.png",

        dpi=150

    )

    plt.close(fig)


def main():

    print("=" * 65)

    print("CASGS-RV GATE ABLATION STUDY")

    print("=" * 65)

    print(

        "Mode: OFFLINE COUNTERFACTUAL TESTING"

    )

    study = GateAblationStudy()

    candidates = []

    decisions = []

    validation_cases = []

    for record, rows, cases in study.run():

        candidates.append(record)

        decisions.extend(rows)

        validation_cases.extend(cases)

        print(

            f"  Gate 1: {record['gate1_passed']} | "

            f"Gate 2: {record['gate2_passed']} | "

            f"Gate 3: {record['gate3_passed']}"

        )

        print(

            f"  Independent safety: "

            f"{record['independent_safe']} | "

            f"Beneficial: "

            f"{record['independent_beneficial']}"

        )

        # Incremental saving.

        pd.DataFrame(candidates).to_csv(

            OUTPUT_DIR
            / "ablation_candidates.csv",

            index=False

        )

        pd.DataFrame(decisions).to_csv(

            OUTPUT_DIR
            / "ablation_decisions.csv",

            index=False

        )

        pd.DataFrame(validation_cases).to_csv(

            OUTPUT_DIR
            / "ablation_validation_cases.csv",

            index=False

        )

    df = pd.DataFrame(decisions)

    if df.empty:

        raise RuntimeError(

            "No ablation candidates evaluated."

        )

    summary = summarize_ablation(df)

    contributions = (
        calculate_gate_contributions(df)
    )

    summary.to_csv(

        OUTPUT_DIR
        / "ablation_summary.csv",

        index=False

    )

    contributions.to_csv(

        OUTPUT_DIR
        / "gate_contributions.csv",

        index=False

    )

    plot_ablation(summary)

    plot_gate_contributions(contributions)

    print("\n" + "=" * 65)

    print("ABLATION RESULTS")

    print("=" * 65)

    print(

        summary.to_string(index=False)

    )

    print("\nINDIVIDUAL GATE CONTRIBUTIONS")

    print(

        contributions.to_string(index=False)

    )

    print(

        "\nGate ablation study completed."

    )

    print(

        "\nGenerating final performance report..."

    )

    generate_final_report()

    print("\n" + "=" * 65)

    print(

        "STEP 13B.6B AND 13B.6C COMPLETED"

    )

    print("=" * 65)


if __name__ == "__main__":

    main()
