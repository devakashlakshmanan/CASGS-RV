
import argparse

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from casgs_rv.core.config import (
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    KP_BASE,
    KI_BASE,
    N_GAIN_SAMPLES
)

from casgs_rv.plant.disturbances import get_scenarios

from casgs_rv.verification.gain_sampling import (
    generate_gain_samples
)

from casgs_rv.verification.safe_region import (
    construct_safe_region
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--samples",

        type=int,

        default=N_GAIN_SAMPLES

    )

    args = parser.parse_args()

    if args.samples <= 0:

        raise ValueError(
            "Sample count must be positive."
        )

    # Create output directory
    output_dir = Path("results")
    output_dir.mkdir(exist_ok=True)

    # Generate gain combinations
    gain_samples = generate_gain_samples(
        n_samples=args.samples
    )

    gain_samples.to_csv(

        output_dir / "gain_samples.csv",

        index=False

    )

    # Load disturbance scenarios
    scenarios = get_scenarios()

    print("=" * 65)
    print("CASGS-RV - Safe Gain Region Construction")
    print("=" * 65)

    print(
        "Gain combinations:",
        len(gain_samples)
    )

    print(
        "Disturbance scenarios:",
        len(scenarios)
    )

    print(

        "Total gain evaluation simulations:",

        len(gain_samples) * len(scenarios)

    )

    # Execute gain evaluation
    results = construct_safe_region(

        gain_samples,

        scenarios

    )

    summary = results["summary"]

    training_data = results["training_data"]

    safe_gains = results["safe_gains"]

    unsafe_gains = results["unsafe_gains"]

    # Save complete datasets
    summary.to_csv(

        output_dir / "gain_evaluation.csv",

        index=False

    )

    training_data.to_csv(

        output_dir / "training_dataset.csv",

        index=False

    )

    safe_gains.to_csv(

        output_dir / "safe_gains.csv",

        index=False

    )

    unsafe_gains.to_csv(

        output_dir / "unsafe_gains.csv",

        index=False

    )

    # Print summary
    print("\n" + "=" * 65)
    print("SAFE GAIN REGION SUMMARY")
    print("=" * 65)

    print(
        "Total gain combinations:",
        len(summary)
    )

    print(
        "Admissible gains:",
        len(safe_gains)
    )

    print(
        "Rejected gains:",
        len(unsafe_gains)
    )

    print(

        "Acceptance percentage:",

        f"{100 * len(safe_gains) / len(summary):.2f}%"

    )

    print(

        "Training dataset rows:",

        len(training_data)

    )

    print(

        "Execution time:",

        f"{results['elapsed_time']:.2f} seconds"

    )

    # Identify best admissible gain
    best_gain = None

    if not safe_gains.empty:

        best_gain = safe_gains.iloc[0]

        print("\nBest sampled admissible gain:")

        print(
            f"Kp: {best_gain['kp']:.6f}"
        )

        print(
            f"Ki: {best_gain['ki']:.6f}"
        )

        print(
            f"Mean cost: "
            f"{best_gain['mean_cost']:.6f}"
        )

        print(
            f"Worst cost: "
            f"{best_gain['worst_cost']:.6f}"
        )

    else:

        print(
            "\nWARNING: No gain pair passed "
            "all tested scenarios."
        )

        print(
            "Do not relax safety constraints "
            "without engineering justification."
        )

    # Scenario-wise pass rate
    scenario_pass_rates = (

        training_data.groupby("scenario")["safe"]

        .mean()

        .sort_values()

        * 100

    )

    print("\nScenario-wise pass rates:")

    print(
        scenario_pass_rates.round(2)
    )

    scenario_pass_rates.to_csv(

        output_dir / "scenario_pass_rates.csv",

        header=["pass_rate_percent"]

    )

    # ======================================
    # Visualization 1: LHS sampling
    # ======================================

    fig1, ax1 = plt.subplots(
        figsize=(9, 7)
    )

    lhs = gain_samples[
        gain_samples["source"] == "LHS"
    ]

    ax1.scatter(

        lhs["kp"],

        lhs["ki"],

        color="royalblue",

        alpha=0.7,

        label="LHS samples"

    )

    ax1.scatter(

        KP_BASE,

        KI_BASE,

        marker="*",

        s=250,

        color="black",

        label="Baseline PI"

    )

    ax1.set_title(
        "Latin Hypercube Gain Sampling"
    )

    ax1.set_xlabel("Kp")
    ax1.set_ylabel("Ki")

    ax1.set_xlim(KP_MIN, KP_MAX)
    ax1.set_ylim(KI_MIN, KI_MAX)

    ax1.legend()
    ax1.grid(True, alpha=0.3)

    fig1.tight_layout()

    fig1.savefig(

        output_dir / "lhs_gain_samples.png",

        dpi=150

    )

    # ======================================
    # Visualization 2: Safe gain samples
    # ======================================

    fig2, ax2 = plt.subplots(
        figsize=(10, 8)
    )

    if not unsafe_gains.empty:

        ax2.scatter(

            unsafe_gains["kp"],

            unsafe_gains["ki"],

            color="red",

            marker="x",

            alpha=0.65,

            label="Rejected gains"

        )

    if not safe_gains.empty:

        ax2.scatter(

            safe_gains["kp"],

            safe_gains["ki"],

            color="green",

            alpha=0.8,

            label="Admissible gains"

        )

    ax2.scatter(

        KP_BASE,

        KI_BASE,

        marker="*",

        s=250,

        color="black",

        label="Baseline PI"

    )

    if best_gain is not None:

        ax2.scatter(

            best_gain["kp"],

            best_gain["ki"],

            marker="D",

            s=130,

            color="gold",

            edgecolor="black",

            label="Best sampled admissible gain"

        )

    ax2.set_title(
        "CASGS-RV - Empirical Safe Gain Samples"
    )

    ax2.set_xlabel("Kp")
    ax2.set_ylabel("Ki")

    ax2.set_xlim(KP_MIN, KP_MAX)
    ax2.set_ylim(KI_MIN, KI_MAX)

    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig2.tight_layout()

    fig2.savefig(

        output_dir / "safe_gain_region.png",

        dpi=150

    )

    # ======================================
    # Visualization 3: Performance cost
    # ======================================

    fig3, ax3 = plt.subplots(
        figsize=(10, 8)
    )

    scatter = ax3.scatter(

        summary["kp"],

        summary["ki"],

        c=np.log1p(summary["mean_cost"]),

        cmap="viridis_r",

        s=55

    )

    fig3.colorbar(

        scatter,

        ax=ax3,

        label="log(1 + Mean Cost)"

    )

    ax3.set_title(
        "Gain Performance Cost Distribution"
    )

    ax3.set_xlabel("Kp")
    ax3.set_ylabel("Ki")

    ax3.grid(True, alpha=0.3)

    fig3.tight_layout()

    fig3.savefig(

        output_dir / "gain_cost_distribution.png",

        dpi=150

    )

    # ======================================
    # Visualization 4: Scenario pass rates
    # ======================================

    fig4, ax4 = plt.subplots(
        figsize=(10, 7)
    )

    scenario_pass_rates.plot(

        kind="barh",

        ax=ax4,

        color="teal"

    )

    ax4.set_title(
        "Disturbance Scenario Pass Rates"
    )

    ax4.set_xlabel("Pass Rate (%)")
    ax4.set_xlim(0, 100)

    ax4.grid(
        True,
        axis="x",
        alpha=0.3
    )

    fig4.tight_layout()

    fig4.savefig(

        output_dir / "scenario_pass_rates.png",

        dpi=150

    )

    plt.show()


if __name__ == "__main__":

    main()
